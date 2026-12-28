import type { ScenarioKind, WorkspacePage } from "./desktop"

export type Page = WorkspacePage | "markets" | "portfolio" | "chat"
type Topic = readonly [string, string]
interface Guide { intro: string; topics: readonly Topic[] }

export const scenarios = [
  { kind: "weekday", mode: "new", title: "Weekday patterns", action: "New weekday calculation",
    detail: "Calendar sequences and out-of-sample evaluation", description: "Hafta başındaki düşüşlerden sonra perşembe ve cuma ne olmuş? Uygun haftalar bulunur ve koşulu karşılayan haftalar sayılır." },
  { kind: "technical-events", mode: "technical", title: "Technical reversals", action: "New technical calculation",
    detail: "Retained indicator events and forward windows", description: "Bir teknik gösterge olayı seçersin. Örneğin fiyat alt Bollinger bandına değdikten sonraki beş seansta herhangi bir gün yükselmesiyle beşinci günün sonunda yükselmiş olması ayrı sonuçlardır." },
  { kind: "catch-up", mode: "catch-up", title: "Sector catch-up", action: "New catch-up calculation",
    detail: "Relative lag and historical catch-up outcomes", description: "Seçtiğin hisselerin getirileri grubun ortancasıyla karşılaştırılır. Çalışma hangi hissenin ne kadar geride kaldığını ve geçmiş örneklerde farkın kapanıp kapanmadığını inceler." },
  { kind: "disclosure-reaction", mode: "disclosure-reaction", title: "Disclosure reactions", action: "New disclosure reaction",
    detail: "Published fundamentals and subsequent price reactions", description: "Bir şirket bildiriminin ardından hissenin getirisi, aynı dönemdeki kıyas endeksinin getirisiyle karşılaştırılır. İzleyen günlerdeki fark, bildirimin tek başına sebep olduğunu göstermez." },
  { kind: "fx-stock", mode: "fx-stock", title: "FX and stock context", action: "New FX and stock calculation",
    detail: "Retained currency and stock association", description: "Kur ve hisse getirilerinin eşleşen tarihlerde birlikte nasıl hareket ettiğini ölçer. Pozitif korelasyon aynı yönde hareket etme eğilimini anlatır." },
] as const satisfies readonly { kind: ScenarioKind; mode: string; title: string; action: string; detail: string; description: string }[]
const review = { mode: "review", action: "Review retained calculation", description: "Önceden kaydedilmiş bir hesabı seçip kaynakları ve kurallarıyla incelemeye alırsın." } as const
export const studyOptions = [...scenarios, review] as const
const studyTopics: Topic[] = scenarios.map(item => [item.action + " · " + item.title, item.description])
const discuss: Topic = ["Discuss source", "Seçtiğin kaynak kaydını Chat’e taşır. Böylece hangi veri hakkında konuştuğun belli olur. Sorunu sohbetten gönderebilirsin."]
const cutoff: Topic = ["Chart cutoff · Cutoff (inclusive)", "Chart details and sources bölümünde görünen, araştırmada kullanılabilecek son gün. Örneğin cuma gününü seçersen sonraki pazartesi grafiğe girmez. Son günün fiyatı eksikse grafikteki son kapanış daha eski olabilir."]

export const pageGuides: Record<Page, Guide> = {
  overview: {
    intro: "Çalışma alanındaki kayıtlı verileri ve son raporları burada görebilirsin.",
    topics: [["New analysis", "Analiz türünü, veri kaynağını ve tarih aralığını seçerek yeni bir çalışma başlat."],
      ["Reports", "Kayıtlı raporları, sonuçları ve kaynakları incele."]],
  },
  markets: {
    intro: "Bir hisse seçip kaydedilmiş fiyatlarını incele. Grafik, seçtiğin veri kopyası ve tarihlerle çizilir.",
    topics: [
      ["Capture prices", "Seçili hissenin kodunu Sources sayfasındaki forma taşır. Orada tarih aralığını kontrol edip gönderdiğinde fiyatlar sağlayıcıdan alınır ve kaydedilir."],
      ["Price snapshot · Captured", "Snapshot, sağlayıcıdan alınmış tarihli veri kopyasıdır. Birden fazla kopya varsa grafiğin kaynağını buradan değiştirirsin. Captured, kopyanın indirildiği zamanı gösterir."],
      ["From · Apply range · Compare ticker", "Başlangıcı, son günü ve istersen ikinci hisseyi seç. Apply range seçimini grafiğe uygular. Tarihleri değiştirdiysen yeni çalışma açmadan önce aralığı uygula."],
      ["Latest saved close", "Görüntülenen aralıkta kayıtlı olan en son kapanış fiyatı. Altındaki tarih, fiyatın ait olduğu seanstır. Canlı fiyatı görmek için kullanılmaz."],
      cutoff,
      ["Missing market sessions", "Seçilen aralıkta işlem yapılması beklenen ama kayıtta veri bulunmayan seansların sayısı. Örneğin 2 görürsen grafikte iki beklenen seans eksiktir. Hafta sonları normalde bu sayıya girmez."],
      ["Price basis · Bollinger bands", "Price basis fiyatların hangi düzeltmelerle gösterildiğini belirtir. Bollinger bands seçeneği fiyatın çevresine hareketli ortalama ve oynaklıktan hesaplanan bantları ekler."],
      ["Historical source eligibility is unverified", "Kaydın bugün elimizde olması, aynı verinin araştırma tarihinde de yayımlanmış olduğunu kanıtlamaz. Bu uyarıyı görürsen grafiği geçmişe dönük betimleme olarak oku."],
      discuss,
      ["Study this chart", "Bu fiyat kaydı ve grafiğe uygulanmış tarihlerle çalışma formunu açar. Parametreleri inceleyip formu gönderdiğinde hesaplama başlar."],
      ["Watchlist · Screener", "Yıldızla işaretlediğin hisseleri Watchlist altında bulursun. Screener, kayıtlı verisi olan hisseleri belirlediğin ölçütlerle tarar."],
    ],
  },
  portfolio: {
    intro: "Sahip olduğun hisseleri alış tarihleriyle kaydet ve belirlediğin bir tarihte kayıtlı fiyatlarla değerle.",
    topics: [
      ["Add holding", "Hisseyi, pay adedini ve alış tarihini gir. Aynı hisseyi farklı günlerde aldıysan ayrı kayıtlar ekleyebilirsin. Bu işlem yerel araştırma portföyüne kayıt ekler."],
      ["Unit cost (TRY)", "Bir pay için ödediğin tutardır. Örneğin 10 payı toplam 800 TL’ye aldıysan buraya 80 girersin. Maliyeti bilmiyorsan boş bırakabilirsin."],
      ["Value", "Değerlemek istediğin kaydı açıp fiyat kaynağını ve tarihi seç. Sonuçta kullanılan kapanış tarihine ve fiyat bazına bak. Kaynak eksikse değerleme yapılamayabilir."],
    ],
  },
  chat: {
    intro: "Sohbet için yerelde çalışan bir Ollama modeli kullanabilirsin. Kayıtlı konuşmaları model bağlantısı olmadan da açabilirsin.",
    topics: [
      ["Sessions · New chat", "Önceki konuşmaya dönmek için soldaki başlığını seç. Önceki soruların yanıtı etkilemesini istemiyorsan New chat ile ayrı bir konuşma aç."],
      ["Connect · Send", "Ollama çalışıyorsa Connect ile bağlan, listeden bir model seç ve sorunu Send ile gönder. Model bağlantısı olmadan hesaplama yapmak için çalışma formunu kullan."],
      ["Kaynak ve model seçimi", "Sorunu göndermeden önce seçili kaynakları ve modeli kontrol et. Bir sohbet yanıtını kullanırken hangi kayıtla desteklendiğine bak. Doğrulanmış araştırma sonucunu History üzerinden inceleyebilirsin."],
      ["Analysis · Allow one study in the next message", "Tek bir kabul edilmiş fiyat kaydı seç. Analysis bölümünü açıp çalışma türünü ve tarihleri belirlediğinde bir sonraki mesaj için bir hafta içi veya teknik hesaplamasına izin verebilirsin."],
      ["Tools used · Tool receipts", "Tools used kullanılan araçların adlarını listeler. Tool receipts satırını açınca Arguments altında araca gönderilen parametreleri, Result altında dönen cevabı görürsün. Örneğin sonuçtaki hisse ve tarih, hangi kaydın okunduğunu kontrol etmene yardım eder."],
      ["Araç çağrısı ne yapar?", "Araç, HARNS’ın belirli bir işi yapan fonksiyonudur. Örneğin kayıtlı kanıtı okumak ve bir çalışma başlatmak ayrı işlemlerdir. Bir çalışma formu açılırsa kaynakları ve tarihleri kontrol edip gönderirsin. Kaydın durumunu History’de izlersin."],
    ],
  },
  sources: {
    intro: "Çalışmaların hangi veriye dayandığını burada görebilir, yeni fiyat verisi kaydedebilir ve kaynak uyarılarını inceleyebilirsin.",
    topics: [
      ["Saved prices · Capture prices", "Saved prices mevcut kopyaları listeler. Yeni bir kopya için Capture prices formunda hisse kodunu ve tarihleri kontrol edip gönder. Aynı hisse için birden fazla tarihli kopya saklanabilir."],
      ["Discuss · Use in study", "Discuss kaydı sohbete ekler. Use in study bu kaynağı seçerek hafta içi örüntüsü formunu açar. Reddedilen kaynakla yeni bir hesap başlatılamaz."],
      ["Rejected · Create derivative", "Reddedilen kopyanın ayrıntılarında hangi satırların sorunlu olduğunu görürsün. Sunuluyorsa Create derivative, eksik açılış, en yüksek, en düşük veya kapanış değeri olan satırları dışarıda bırakan ayrı bir kopya üretir. Eksik günlerin fiyatı tahmin edilmez."],
      ["Research context", "Fiyat serisine ek olarak çalışmanın kullanabileceği bildirim ve makroekonomik kaynak kayıtlarını burada incele. Kaynağın hangi tarihte erişilebilir olduğunu kontrol et."],
    ],
  },
  study: {
    intro: "Yanıtlamak istediğin soruya göre aşağıdaki çalışma türlerinden birini seç. Kaynağı ve tarihleri kontrol edip formu gönder. Sonuca History üzerinden dönebilirsin.",
    topics: [...studyTopics, [review.action, review.description], ["Study start · Out-of-sample start · Analysis cutoff", "İlk tarih araştırma aralığını başlatır, son tarih kullanılabilecek son günü belirler. Hafta içi ve teknik çalışmalarda Out-of-sample start alanına test döneminin ilk gününü gir. Böylece erken dönemde görülen örüntünün sonraki tarihlerde de görülüp görülmediğine bakabilirsin."], ["Strict · Descriptive", "Strict, tarihsel olarak kullanılabilirliği kanıtlanmış girdileri arar. Descriptive, kaydedilmiş veride görülen örüntüyü sınırlamalarıyla raporlar. Kaynak veya izleyen seanslar eksikse bazı sonuçlar verilemeyebilir."]],
  },
  history: {
    intro: "Burada daha önce başlatılmış çalışmalar bulunur. Bir satır seçerken önce çalışma türüne ve tarihe bak. Sonucu açmak için Open report düğmesini kullan.",
    topics: [
      ["Open report · Discuss", "Open report, seçtiğin çalışmanın kayıtlı ayrıntılarını açar. Sonucu, dayandığı kaynakları ve uyarıları inceleyebilirsin. Discuss bu çalışmayı sohbetin bağlamına ekler."],
      ["Research runs · Study operations", "Research runs kaydedilmiş çalışmaları gösterir. Study operations, gönderdiğin işlemlerin takibidir. Check status mevcut durumu sorgular. Resume study sunuluyorsa aynı işlemi sürdürmeyi dener."],
      ["Harness state · Assessment", "İlki çalışmanın süreçte hangi aşamada olduğunu, ikincisi kaydedilmiş değerlendirmeyi gösterir. Not assessed görüyorsan henüz değerlendirme kaydedilmemiştir."],
      ["Lifecycle · Tool receipts", "Lifecycle gerçekleşen adımları sırasıyla gösterir. Tool receipts, hangi aracın çağrıldığını ve kontrolden ne sonuç döndüğünü kaydeder. Blocking reasons bölümünde bir sonucun neden engellendiğini okuyabilirsin."],
      ["Model yorumu ve inceleme", "Modelin önerdiği yorum kayıtlı kanıtla karşılaştırılır. Reddedilmişse nedeni ayrıntılarda görünür. İnsan incelemesi sunulduğunda kararını ayrıca kaydedebilirsin."],
      ...studyTopics,
    ],
  },
  workspace: {
    intro: "Yerel çalışma alanının bağlantısını ve depolama durumunu buradan kontrol et.",
    topics: [
      ["Local workspace · Refresh", "Connection, arayüz ile yerel uygulama arasındaki bağlantıdır. SQLite, çalışmaların kayıtlarını tutar. Refresh mevcut durumu yeniden okur."],
      ["External clients · Copy server configuration", "Claude Code gibi bir istemciyi HARNS araçlarına bağlamak için gereken MCP ayarını panoya kopyalar. İstemciye eklediğinde o istemci, izin verilen araçları keşfedip çağırabilir."],
    ],
  },
}
