"""Bind ordinary research questions to bounded historical calculations."""

import re
import unicodedata
from calendar import monthrange
from dataclasses import asdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID, uuid4

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.chat_research import (
    advance,
    divergence,
    pct,
    period_return,
    regime_summary,
    simulate,
    squeeze,
)
from harns.analytics.indicators import IndicatorPoint, calculate_indicators
from harns.application.disclosure_research import read_disclosure_evidence
from harns.application.price_research import PriceResearchInput, load_price_research
from harns.application.research import CompletedRun, ResearchRepository
from harns.application.snapshots import ArtifactRef, ArtifactStore, canonical_json
from harns.application.verification import retain_verified
from harns.domain.calendar import MarketCalendar
from harns.domain.prices import PriceBar

_MONTHS = (
    "ocak",
    "subat",
    "mart",
    "nisan",
    "mayis",
    "haziran",
    "temmuz",
    "agustos",
    "eylul",
    "ekim",
    "kasim",
    "aralik",
)
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](20\d{2})\b|\b(20\d{2}-\d\d-\d\d)\b")
_TICKER = re.compile(r"\b[A-Z][A-Z0-9]{2,6}(?:\.IS)?\b")
_METHOD = "Günlük fiyatlar, Wilder RSI(14) ve Bollinger SMA(20) ± 2 standart sapma."
_SOURCE_WARNING = (
    "Sonradan alınmış fiyat arşiviyle betimsel analiz. Tarihsel veri erişilebilirliği "
    "doğrulanmış sayılmaz."
)


def plain(text: str) -> str:
    return "".join(
        c
        for c in unicodedata.normalize("NFKD", text.lower().replace("ı", "i"))
        if not unicodedata.combining(c)
    )


def _months(text: str) -> list[tuple[int, int]]:
    names = "|".join(_MONTHS)
    values = []
    for item in re.finditer(rf"\b({names})(?:\s*[–-]\s*({names}))?\s+(20\d\d)\b", text):
        first, last, year = item.groups()
        values.append((int(year), _MONTHS.index(first) + 1))
        if last:
            values.append((int(year), _MONTHS.index(last) + 1))
    return values


def _last(y: int, m: int) -> date:
    return date(y, m, monthrange(y, m)[1])


def _intent(text: str) -> str | None:
    if "bolum" in text and ("kanit" in text or "catch_up" in text):
        return "evidence_gate"
    if "bilanco" in text and ("kap" in text or "aciklan" in text):
        return "disclosure_reaction"
    if "ertesi gun" in text and ("al" in text and "sat" in text):
        return "next_open_backtest"
    if "uyumsuz" in text and "rsi" in text:
        return "rsi_divergence"
    if ("daralma" in text or "squeeze" in text or "en dar" in text) and "bollinger" in text:
        return "bollinger_squeeze"
    if "rejim" in text and "bollinger" in text:
        return "band_regimes"
    if "anormal getiri" in text and ("hacim" in text or "sektor" in text):
        return "relative_rally"
    if "toplam getiri" in text and (
        "sirala" in text or "drawdown" in text or "maksimum dusus" in text
    ):
        return "period_performance"
    if (
        "rsi" in text
        and ("dip" in text or "dib" in text)
        and ("yukselis" in text or "reversal_candidate" in text)
    ):
        return "low_to_cutoff"
    if (
        "rsi" in text
        and "bollinger" in text
        and ("tarih" in text or "olay" in text or "donus" in text)
    ):
        return "rsi_band_events"
    return None


def _bars(
    bars: dict[date, PriceBar],
    points: tuple[IndicatorPoint, ...],
    days: tuple[date, ...],
    start: date,
    text: str,
    months: list[tuple[int, int]],
) -> str:
    rising = bool(re.search(r"\b80\b", text) and "ust" in text)
    threshold_match = re.search(r"rsi(?:\s*\(\d+\))?[^\d]{0,20}(\d{1,2})", text)
    threshold = Decimal(threshold_match[1]) if threshold_match else Decimal(80 if rising else 30)
    month_set = set(months) if len(months) > 1 else set()
    strict = "altina dustu" in text and "ya da" not in text
    rows = []
    first_in_month: dict[tuple[int, int], tuple[date, Decimal | None]] = {}
    prev = None
    for i, p in enumerate(points):
        b = bars.get(p.session_date)
        if (
            b
            and p.rsi is not None
            and p.session_date >= start
            and (not month_set or (p.session_date.year, p.session_date.month) in month_set)
        ):
            if rising and prev is not None and prev <= threshold < p.rsi:
                band = p.bb_upper
                note = (
                    "kapanış ve gün içi üstünde"
                    if band and b.close > band
                    else (
                        "gün içi üstünde"
                        if band and b.high > band
                        else "üstüne çıkmadı"
                        if band
                        else "bant yok"
                    )
                )
                rows.append(
                    f"| {p.session_date} | {p.rsi:.2f} | {b.high:.2f} / {b.close:.2f} | "
                    f"{f'{band:.2f}' if band else '—'} | {note} | "
                    f"{pct(advance(bars, days, i, 20))} |"
                )
            elif (
                not rising
                and p.bb_lower is not None
                and b.low <= p.bb_lower
                and (p.rsi < threshold if strict else p.rsi <= threshold)
            ):
                r10, r20 = (advance(bars, days, i, n) for n in (10, 20))
                key = p.session_date.year, p.session_date.month
                first_in_month.setdefault(key, (p.session_date, r20))
                note = (
                    "başarılı"
                    if r20 is not None and r20 > 0
                    else "başarısız"
                    if r20 is not None
                    else "bekleniyor"
                )
                rows.append(
                    f"| {p.session_date} | {p.rsi:.2f} | {b.low:.2f} | {p.bb_lower:.2f} | "
                    f"{pct(r10)} | {pct(r20)} · {note} |"
                )
        prev = p.rsi if b else None
    headers = (
        "Tarih | RSI | Gün içi zirve / kapanış | Üst bant | İhlal | +20"
        if rising
        else "Tarih | RSI | Gün içi dip | Alt bant | +10 | +20 ve dönüş"
    )
    detail = (
        f"RSI ≤{threshold} seviyesinden >{threshold} seviyesine geçişler. Üst bant ihlali için "
        f"fiyatın bandı kesin aşması gerekir."
        if rising
        else "Her uygun seans ayrı olay. Alt banda dokunuş için gün içi dip ≤ alt bant. "
        "Pozitif +20 kapanış getirisi başarılı dönüş kabul edilir."
    )
    if month_set and first_in_month:
        comparable = "; ".join(
            f"{day} · {pct(reaction)}" for day, reaction in first_in_month.values()
        )
        detail += f" Her ayın ilk uygun olayıyla karşılaştırma: {comparable}."
    return _table(headers, rows) + "\n\n" + detail


def _table(headers: str, rows: list[str]) -> str:
    if not rows:
        return "Bu tanıma uyan, ölçülebilir olay bulunmadı."
    return "\n".join(
        (f"| {headers} |", "|" + "|".join("---" for _ in headers.split("|")) + "|", *rows)
    )


class SnapshotCatalog(Protocol):
    def snapshots(self, *, provider_symbol: str | None = None) -> list[dict[str, object]]: ...


class DisclosureCatalog(Protocol):
    def recent(self, limit: int) -> tuple[ArtifactRef, ...]: ...


class ChatResearch:
    def __init__(
        self,
        artifacts: ArtifactStore,
        repository: ResearchRepository,
        catalog: SnapshotCatalog,
        calendar: MarketCalendar,
        disclosure_catalog: DisclosureCatalog,
    ) -> None:
        self.artifacts, self.repository, self.catalog, self.calendar = (
            artifacts,
            repository,
            catalog,
            calendar,
        )
        self.disclosure_catalog = disclosure_catalog

    @staticmethod
    def operation(question: str) -> str | None:
        return _intent(plain(question)) if _TICKER.search(question) else None

    def __call__(self, question: str, *, model_selected: bool = False) -> dict[str, str] | None:
        text = plain(question)
        operation = self.operation(question)
        symbols = tuple(
            dict.fromkeys(
                match.removesuffix(".IS") + ".IS"
                for match in _TICKER.findall(question)
                if match.removesuffix(".IS")
                not in {"RSI", "BIST", "TRY", "KAP", "SMA", "PASS", "HARD", "VE"}
            )
        )
        if operation is None or not symbols:
            return None
        for period in re.findall(r"rsi\s*\((\d+)\)", text):
            if int(period) != 14:
                return self._finish(
                    question,
                    operation,
                    (),
                    "INVESTIGATE",
                    "Bu hesap şu anda RSI(14) kullanıyor. İstenen pencere desteklenmiyor.",
                    {},
                )
        # The workspace catalog, never user text, selects the immutable source IDs.
        dates = [
            date.fromisoformat(iso) if iso else date(int(y), int(m), int(d))
            for d, m, y, iso in _NUMERIC_DATE.findall(text)
        ]
        months = _months(text)
        sources = {}
        missing = []
        for symbol in symbols[:6]:
            candidates = self.catalog.snapshots(provider_symbol=symbol)
            eligible = [s for s in candidates if not s["rejected"] and s["row_count"]]
            if dates:
                eligible = [
                    s for s in eligible if date.fromisoformat(str(s["end_exclusive"])) > max(dates)
                ]
            if not eligible:
                missing.append(symbol)
                continue
            sources[symbol] = max(eligible, key=lambda s: int(str(s["row_count"])))
        if missing:
            return self._finish(
                question,
                operation,
                (),
                "INVESTIGATE",
                "İstenen tarihleri kapsayan kayıtlı fiyat bulunamadı: " + ", ".join(missing),
                {},
            )
        end = (
            max(dates)
            if dates
            else min(
                date.fromisoformat(str(s["end_exclusive"])) - timedelta(days=1)
                for s in sources.values()
            )
        )
        start = (
            min(dates)
            if len(dates) > 1
            else date(*months[0], 1)
            if months
            else max(date.fromisoformat(str(s["start"])) for s in sources.values())
        )
        if months:
            start = min(start, date(*months[0], 1))
        if start >= end or (end - start).days > 3700:
            return self._finish(
                question,
                operation,
                (),
                "INVESTIGATE",
                "Başlangıç ve bitiş tarihlerini doğrulayın.",
                {},
            )
        ids = tuple(UUID(str(s["snapshot_id"])) for s in sources.values())
        inputs = [
            load_price_research(
                identity,
                start,
                end,
                self.artifacts,
                self.repository,
                calendar=self.calendar,
                descriptive=True,
            )
            for identity in ids
        ]
        refs: dict[str, dict[str, Any]] = {
            symbol: {
                "snapshot_id": str(item.snapshot.snapshot_id),
                "prices": asdict(item.snapshot.prices),
                "calendar": asdict(item.calendar_ref),
                "coverage": item.coverage,
                "source": item.source_quality,
                "warnings": item.warnings,
            }
            for symbol, item in zip(sources, inputs, strict=True)
            if item.snapshot.prices is not None
        }
        issues = tuple(dict.fromkeys(reason for item in inputs for reason in item.blocked))
        if issues:
            return self._finish(
                question, operation, ids, "INVESTIGATE", "Veri kapısı: " + ", ".join(issues), refs
            )
        with financial_arithmetic():
            if operation == "disclosure_reaction":
                body, complete = self._disclosure(text, inputs, end, refs)
            else:
                body, complete = self._measure(operation, text, inputs, start, end, dates, months)
        return self._finish(
            question,
            operation,
            ids,
            "PASS_WITH_WARNINGS" if complete else "INVESTIGATE",
            body,
            refs,
            model_selected=model_selected,
        )

    def _measure(
        self,
        operation: str,
        text: str,
        inputs: list[PriceResearchInput],
        start: date,
        end: date,
        dates: list[date],
        months: list[tuple[int, int]],
    ) -> tuple[str, bool]:
        target = inputs[0]
        bars = {b.session_date: b for b in target.bars}
        days = target.sessions
        points = calculate_indicators(bars, days, end)
        in_window = [bars[d] for d in days if d >= start and d in bars]
        if not in_window:
            return "İstenen pencerede işlem gözlemi yok.", False
        if operation == "period_performance":
            ranked_rows = []
            common = set.intersection(
                *(
                    {b.session_date for b in series_input.bars if start <= b.session_date <= end}
                    for series_input in inputs
                )
            )
            if len(common) < 2:
                return "Getiri için en az iki ortak fiyat seansı gerekiyor.", False
            first_day, last_day = min(common), max(common)
            for series_input in inputs:
                subset = [b for b in series_input.bars if first_day <= b.session_date <= last_day]
                subset.sort(key=lambda b: b.session_date)
                raw, total, dd, peak, trough, high = period_return(subset)
                ranked_rows.append(
                    (
                        total,
                        f"| {series_input.snapshot.symbol} | {first_day} / {subset[0].close:.2f} | "
                        f"{last_day} / {subset[-1].close:.2f} | {pct(raw)} | {pct(total)} | "
                        f"{pct(dd)} | {peak} → {trough} | {high} |",
                    )
                )
            return _table(
                "Hisse | İlk kapanış | Son kapanış | Fiyat getirisi | Toplam getiri | Maks. "
                "düşüş | Düşüş zirvesi ve dibi | Mutlak zirve",
                [r for _, r in sorted(ranked_rows, reverse=True)],
            ) + (
                "\n\nToplam getiri, temettülerin kapanışta yeniden yatırılmasıyla bileşik "
                "hesaplandı. "
                "Maksimum düşüş bölünme düzeltilmiş kapanış serisinin önceki zirvesine göre "
                "ölçüldü."
            ), True
        if operation == "rsi_band_events":
            return _bars(bars, points, days, start, text, months), True
        if operation == "low_to_cutoff":
            low_window = [
                b
                for b in in_window
                if not months or (b.session_date.year, b.session_date.month) == months[0]
            ]
            if not low_window:
                return "Dip aralığında kapanış bulunamadı.", False
            low = min(low_window, key=lambda b: b.close)
            last = in_window[-1]
            highs = [
                f"{p.session_date} · {p.rsi:.2f}"
                for p in points
                if low.session_date <= p.session_date and p.rsi is not None and p.rsi > 80
            ]
            final = next(p for p in points if p.session_date == last.session_date)
            return (
                f"Başlangıç penceresinin en düşük kapanışı {low.session_date} tarihinde "
                f"{low.close:.2f}. "
                f"{last.session_date} kapanışı {last.close:.2f}. Yükseliş "
                f"{pct(last.close / low.close - 1)}.\n\n"
                f"RSI >80: {', '.join(highs) or 'görülmedi'}. Kesim RSI: "
                f"{f'{final.rsi:.2f}' if final.rsi is not None else 'eksik'}. "
                "TECHNICAL_REVERSAL_CANDIDATE etiketi verilmedi. Geçmiş aşırı alım tek başına "
                "aşağı dönüş teyidi sağlamaz. "
                "Dönüş için kesim tarihine kadar tanımlı fiyat teyidi ve uygun veri kapısı gerekir."
            ), True
        if operation == "rsi_divergence":
            rows = divergence(points, bars, days, start)
            note = ""
            if months:
                for year, month in months:
                    candidates = [
                        b
                        for b in in_window
                        if (b.session_date.year, b.session_date.month) == (year, month)
                    ]
                    if candidates:
                        top = max(candidates, key=lambda b: b.high)
                        found = any(f"→ {top.session_date} |" in row for row in rows)
                        note += (
                            f"\n{year}-{month:02d} ayının gün içi zirvesi "
                            f"{top.session_date}. Bu zirve "
                            f"{'aday' if found else 'bu kurala göre aday değil'}."
                        )
            return (
                "Fiyat pivotu ±3 seans, benzersiz gün içi zirve. Ardışık pivotlar 5–60 seans "
                "aralıklı, "
                "ikinci zirve eşit/yüksek ve o günkü RSI en az 3 puan düşük. Teyit üçüncü sağ "
                "seansta; "
                "+20 getiri teyit kapanışından.\n\n"
                + _table("Pivotlar | Fiyat zirveleri | RSI | Teyit | +20", rows)
                + note
            ), True
        if operation == "bollinger_squeeze":
            return (
                "Genişlik (üst − alt) / orta band. Penceredeki alt %10, ardışık günler tek "
                "bölüm; en dar beş bölüm. "
                "Bölüm sonrası 20 seansta ilk bant dışı kapanış kırılım. Sonraki 3 seansta "
                "banda dönüş sahte kırılım ölçütü. "
                "Yüzdelik sıralama geriye dönük.\n\n"
                + _table(
                    "Daralma dönemi | En dar | Kırılım ve sahte kırılım kontrolü | +20",
                    squeeze(points, bars, days, start),
                )
            ), True
        if operation == "band_regimes" and len(months) >= 2:
            first = date(*months[0], 1)
            middle = (
                _last(*months[1]) if len(months) >= 3 else min(end, first + timedelta(days=365))
            )
            second = date(*months[-1], 1)
            up_row, up_rates = regime_summary(bars, days, points, first, middle)
            down_row, down_rates = regime_summary(bars, days, points, second, end)
            differences = [
                f"+{horizon} pozitif getiri oranı farkı ilk rejim lehine "
                f"{100 * (up - down):+.2f} yüzde puan."
                for horizon, up, down in zip((5, 10), up_rates, down_rates, strict=True)
                if up is not None and down is not None
            ]
            return (
                _table(
                    "Rejim | Olay | +5 n | Ort. +5 | Med. +5 | Pozitif +5 | +10 n | Ort. +10 "
                    "| Med. +10 | Pozitif +10",
                    [up_row, down_row],
                )
                + "\n\n"
                + " ".join(differences)
                + "\n\nDüşük ≤ alt bant; bant altı kapanışlar da bu tanıma girer. Her uygun "
                "seans bir olay. "
                "Yalnız rejim içinde tamamlanan ufuklar sayıldı. Sonuçları ortalama ve "
                "medyanla, başarı oranını örneklem sayısıyla birlikte okuyun. "
                "Canlı rejim için bir önceki kapanışın SMA(200) konumu ve ortalamanın eğimi "
                "önceden kaydedilebilir."
            ), True
        if operation == "relative_rally" and len(inputs) >= 2 and months:
            y, m = months[0]
            stop = _last(*months[-1])
            eligible = [b for b in in_window if date(y, m, 1) <= b.session_date <= stop]
            if len(eligible) < 2:
                return "Ralli penceresinde yetersiz fiyat var.", False
            low = a = b = eligible[0]
            gain = Decimal(0)
            for current in eligible[1:]:
                if current.close / low.close - 1 > gain:
                    a, b, gain = low, current, current.close / low.close - 1
                if current.close < low.close:
                    low = current
            comparison_rows = []
            for series_input in inputs:
                peer = {bar.session_date: bar for bar in series_input.bars}
                first_bar, last_bar = peer.get(a.session_date), peer.get(b.session_date)
                change = last_bar.close / first_bar.close - 1 if first_bar and last_bar else None
                comparison_rows.append(
                    f"| {series_input.snapshot.symbol} | {pct(change)} | "
                    f"{pct(gain - change if change is not None else None)} |"
                )
            p = next(p for p in points if p.session_date == b.session_date)
            return (
                f"Ralli tanımı pencere içindeki en büyük dipten sonraki kapanış yükselişi. "
                f"{a.session_date} → {b.session_date}, "
                f"{days.index(b.session_date) - days.index(a.session_date)} seans, {pct(gain)}. "
                f"Zirvede kapanış {b.close:.2f}, RSI {p.rsi:.2f}, üst band {p.bb_upper:.2f}, "
                f"hacim / 20 seans ortalaması {p.relative_volume:.2f}×.\n\n"
                + _table("Seri | Aynı dönem getiri | Hedef eksi karşılaştırma", comparison_rows)
                + "\n\nFarklar göreli performansı ölçer. Şirkete özgü neden payı için "
                "eşzamanlı KAP ve daha geniş sektör karşılaştırması gerekir."
            ), True
        if operation == "next_open_backtest" and len(dates) >= 3:
            split = sorted(set(dates))[-2]
            flow = "trend takip" in text or "orta bollinger" in text
            hold_match = re.search(r"(\d+)\s+islem gunu sonra", text)
            hold = None if flow else int(hold_match[1]) if hold_match else 10
            cost_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:bps|baz puan)", text)
            cost = Decimal(cost_match[1].replace(",", ".")) if cost_match else Decimal(10)
            if (hold is not None and not 1 <= hold <= 252) or not 0 <= cost < 1000:
                return "Bekleme süresi veya işlem maliyeti desteklenen aralığın dışında.", False
            return self._backtest(bars, days, points, start, split, end, hold, cost)
        if operation == "evidence_gate":
            context = []
            for item in inputs:
                series = {bar.session_date: bar for bar in item.bars}
                if end not in series:
                    continue
                point = calculate_indicators(series, item.sessions, end)[-1]
                bar = series[end]
                index = item.sessions.index(end)
                start_bar = series.get(item.sessions[index - 20]) if index >= 20 else None
                change = bar.close / start_bar.close - 1 if start_bar else None

                def show(value: Decimal | None) -> str:
                    return f"{value:.2f}" if value is not None else "—"

                context.append(
                    f"| {item.snapshot.symbol} | {bar.close:.2f} | {show(point.rsi)} | "
                    f"{show(point.bb_lower)} / {show(point.bb_middle)} / "
                    f"{show(point.bb_upper)} | {show(point.relative_volume)}× | {pct(change)} |"
                )
            return (
                "### Gözlenen bağlam\n\n"
                + _table(
                    "Seri | Kapanış | RSI | Alt / orta / üst bant | Göreli hacim | Son 20 seans",
                    context,
                )
                + "\n\n### Eğitsel analitik durum\n\n"
                "Bölüm 25 için yetkili eylem seti ve tüm zorunlu kanıtların kaydı gerekli. "
                "POTENTIAL_CATCH_UP_CANDIDATE etiketi verilmedi. Tek başına göreli fiyat "
                "farkı etiket yetkisi sağlamaz."
            ), False
        return "Analiz aralığı veya yöntem için ek parametre gerekiyor.", False

    def _disclosure(
        self,
        text: str,
        inputs: list[PriceResearchInput],
        end: date,
        evidence: dict[str, dict[str, Any]],
    ) -> tuple[str, bool]:
        period = re.search(r"\b(20\d{2})\s+(\d)\.?\s+ceyrek\b", text)
        index = next((item for item in inputs if item.snapshot.symbol == "XU100.IS"), None)
        if period is None or index is None:
            return "KAP analizi için mali yıl, çeyrek ve XU100 fiyatı gerekiyor.", False
        target = inputs[0]
        ticker = target.snapshot.symbol.removesuffix(".IS")
        year, quarter = map(int, period.groups())
        labels = {1: "3 aylik", 2: "6 aylik", 3: "9 aylik", 4: "yillik"}
        sources = {}
        for ref in self.disclosure_catalog.recent(64):
            try:
                record, capture = read_disclosure_evidence(ref, self.artifacts)
            except (ValueError, OSError):
                continue
            if (
                ticker in record.issuer_labels
                and record.fiscal_year == year
                and plain(record.period_label) == labels.get(quarter)
            ):
                sources[record.disclosure_id] = (record, ref, capture)
        if len(sources) != 1:
            return "Çeyreğe ait tek bir doğrulanabilir KAP kaydı bulunamadı.", False
        source, ref, capture = next(iter(sources.values()))
        published = datetime.fromisoformat(source.reported_local_time)
        bars = {bar.session_date: bar for bar in target.bars}
        benchmark = {bar.session_date: bar for bar in index.bars}
        sessions = target.sessions
        anchor = [
            i
            for i, day in enumerate(sessions)
            if datetime.combine(
                day, time(12, 40) if day in self.calendar.half_days else time(18, 10)
            )
            <= published
        ]
        if not anchor or published.date() > end:
            return "Açıklamanın öncesinde kapsanan kapanış bulunamadı.", False
        i = anchor[-1]
        if sessions[i] not in bars or sessions[i] not in benchmark:
            return "Açıklama referans seansı için eşlenmiş fiyat yok.", False
        evidence["KAP"] = {
            "disclosure_id": source.disclosure_id,
            "url": source.source_url,
            "capture": asdict(capture),
            "document": asdict(ref),
        }
        points = calculate_indicators(bars, sessions, end)
        rows = []
        complete = True
        for n in (1, 5, 20):
            stock, market = (advance(series, sessions, i, n) for series in (bars, benchmark))
            complete = complete and stock is not None and market is not None
            move = stock - market if stock is not None and market is not None else None
            pos = i + n
            rsi = points[pos].rsi if pos < len(points) else None
            rows.append(
                f"| {n} | {sessions[pos] if pos < len(sessions) else '—'} | "
                f"{pct(stock)} | {pct(market)} | {pct(move)} | "
                f"{f'{rsi:.2f}' if rsi is not None else '—'} |"
            )
        anchor_rsi = points[i].rsi
        first = sessions[i + 1] if i + 1 < len(sessions) else "—"
        return (
            f"[KAP {source.disclosure_id}]({source.source_url}) · Türkiye saatiyle {published}. "
            f"Referans kapanış {sessions[i]} · {bars[sessions[i]].close:.2f}. İlk uygun seans "
            f"{first}. "
            f"Referans RSI {f'{anchor_rsi:.2f}' if anchor_rsi is not None else '—'}. "
            "Gösterilen yayın saati ve seans kapanış varsayımları kullanıldı.\n\n"
            + _table("Ufuk | Seans | Hisse | XU100 | Hisse − XU100 | RSI", rows)
            + "\n\nAnormal getiri basit piyasa farkıdır. Bilanço ve momentum için nedensel "
            "pay ölçülmedi. "
            "Daha uzun açıklama öncesi pencerede piyasa betası tahmin edilebilir. Benzer "
            "momentumlu "
            "kontrol hisseleri ve çakışan haberler ayrı incelenmelidir."
        ), complete

    def _backtest(
        self,
        bars: dict[date, PriceBar],
        days: tuple[date, ...],
        points: tuple[IndicatorPoint, ...],
        start: date,
        split: date,
        end: date,
        hold: int | None,
        cost: Decimal,
    ) -> tuple[str, bool]:
        rows = []
        note = []
        complete = True
        for a, b in ((start, split - timedelta(days=1)), (split, end)):
            result, missing = simulate(
                bars,
                days,
                points,
                a,
                b,
                hold=hold,
                entry_rsi=Decimal(50 if hold is None else 30),
                cost=cost,
            )
            if result is None:
                complete = False
                note.append(f"{a} – {b} aralığında fiyatı eksik seans: {missing}.")
                continue
            strategy, benchmark, ledger = result

            def sharpe(value: Decimal | None) -> str:
                return f"{value:.2f}" if value is not None else "—"

            rows.append(
                f"| {a} – {b} | {strategy.closed_trades} | {pct(strategy.win_rate)} | "
                f"{pct(strategy.total_return)} | {sharpe(strategy.annualized_sharpe)} | "
                f"{pct(-strategy.max_drawdown)} | "
                f"{pct(benchmark.total_return)} | {sharpe(benchmark.annualized_sharpe)} | "
                f"{pct(-benchmark.max_drawdown)} |"
            )
            if a == split and ledger.trades:
                contributions = [
                    (f"{t.entry.session_date} → {t.exit.session_date}", t.pnl)
                    for t in ledger.trades
                ]
                if ledger.final_quantity and ledger.fills and ledger.unrealized_pnl is not None:
                    assert ledger.equity is not None
                    entry = ledger.fills[-1]
                    contributions.append(
                        (
                            f"{entry.session_date} → {ledger.equity[-1].session_date} (açık)",
                            ledger.unrealized_pnl,
                        )
                    )
                ranked = sorted(contributions, key=lambda item: item[1], reverse=True)
                note.extend(f"{label}: {pnl:+.2f} TL" for label, pnl in ranked[:3])
                assert ledger.final_equity is not None
                gain = ledger.final_equity - Decimal(10000)
                best = ranked[0][1]
                if gain > 0:
                    note.append(f"En büyük pozisyon, net kârın {pct(best / gain)} kadarını üretti.")
                note.append(
                    "En yüksek pozisyonun katkısı çıkarıldığında, diğer dolumlar sabit "
                    f"varsayımıyla net getiri {pct((gain - best) / Decimal(10000))}."
                )
        return (
            f"Giriş ve çıkış sonraki seans açılışında; giriş ve çıkışta {cost} baz puan "
            f"komisyon, tek pozisyon, "
            "başlangıç 10.000 TL. Dönemler bağımsız başlar. Açık işlem dönem kapanışında "
            "değerlenir. "
            "Sharpe günlük, risksiz oran sıfır, 252 seans. Temettü hariç.\n\n"
            + _table(
                "Dönem | İşlem | Kazanma | Net | Sharpe | Maks. düşüş | Al-tut | Al-tut "
                "Sharpe | Al-tut düşüş",
                rows,
            )
            + "\n\n"
            + "\n\n".join(note)
            + "\n\nTek bir örneklem dışı dönem ve işlem sayısı kuralın doğrulandığını "
            "göstermeye yetmez."
        ), complete

    def _finish(
        self,
        question: str,
        operation: str,
        ids: tuple[UUID, ...],
        gate: str,
        answer: str,
        evidence: dict[str, dict[str, Any]],
        *,
        model_selected: bool = False,
    ) -> dict[str, str]:
        lines = [answer, _METHOD, _SOURCE_WARNING, f"Veri kapısı **{gate}**."]
        for index, (symbol, entry) in enumerate(evidence.items(), 1):
            source = (
                f"Fiyat kaydı `{entry['snapshot_id']}`"
                if "snapshot_id" in entry
                else f"[KAP {entry['disclosure_id']}]({entry['url']})"
            )
            lines.append(f"E{index} · {symbol} · {source}")
            derivation = entry.get("source", {}).get("derivation") or {}
            if derivation.get("kind") == "cross_checked_session_supplement":
                lines.append(
                    f"E{index} · {derivation['session_date']} tamamlaması "
                    f"[OHLCV]({derivation['primary_url']}) ve "
                    f"[fiyat çapraz kontrolü]({derivation['crosscheck_url']})."
                )
        document = {
            "workflow": "chat_research",
            "operation": operation,
            "question": question,
            "answer": answer,
            "gate": gate,
            "selection": "model" if model_selected else "harness",
            "evidence": evidence,
        }
        ref = retain_verified(canonical_json(document), self.artifacts)
        run = self.repository.save_run(CompletedRun(uuid4(), uuid4(), ids, ref))
        lines.append(f"Hesap kaydı `{run.run_id}`.")
        return {
            "text": "\n\n".join(lines),
            "operation": operation,
            "receipt": str(run.run_id),
            "gate": gate,
        }
