"""Operator-scoped routing questions for the corpus recorder's format strings."""

QUESTIONS = {
    "weekday": [
        # Turkish
        "Pazartesiden çarşambaya her gün düşen {s}, perşembe ve cuma üst üste artıya geçmiş mi? "
        "{d} sınırıyla iki dönemi ayrı say.",
        "{s} için aklımda kalan şu: hafta üç ekside açılıyor, son iki gün toparlıyor. Teste "
        "ayrılan haftalar {d} gününe kadar bunu destekliyor mu?",
        "Bir haftayı ancak ilk üç kapanış da bir öncekinden düşükse seç. {s} hissesinde {d} "
        "itibarıyla bu haftaların kaçı testte iki yükselişle bitti?",
        "{d} tarihli notum için {s} hafta içi çalışmasının test bölümündeki tam eşleşme ve "
        "başarısızlık sayılarını isterim.",
        "pzt salı çarş düşüş, perş cuma ne olmuş? {s} için test kısmına bak, son tarih {d}.",
        "Sonraki örneklemi ayrı tutunca {s} için haftanın başındaki üç kaybı izleyen iki seansın "
        "getirisi nasıl? Kayıtları {d} ile sınırla.",
        "{s} haftaya üç günlük düşüşle başladığında cuma kapanışı çarşambayı aşmış mı? İlk "
        "dönemle test dönemini {d} kesiminde kıyasla.",
        "Takvim örüntüsünü ararken ayırdığımız haftalarda kaç gözlem var? {d} tarihine kadar {s} "
        "için ilk üç gün düşüş, son iki gün yükseliş dizisini say.",
        "{d} kesiminde {s} için holdout sonucunu merak ettim. Pazartesi, salı, çarşamba önceki "
        "kapanışa göre eksiyse perşembe ve cuma artıda mı?",
        "{s} hafta içi örüntüsünde testte cuma günü artıda bitenlerle hem perşembe hem cuma "
        "yükselenleri ayırabilir misin? {d} son gün.",
        "Arşivi {d} tarihinde kes. {s} için hafta başındaki üç eksi kapanışın ardından hafta "
        "sonuna kadarki getiriyi iki örneklemde de masrafla değerlendir.",
        "ilk uc is gunu geri gelen {s} son iki gunde toparliyo mu, test doneminde de? veri {d} "
        "ile sinirli.",
        "{s} için pazartesiden çarşambaya düşüş şartını kaldırınca çarşamba-cuma ortalaması "
        "nasıl değişiyor? {d} kesimli çalışmanın iki dönemini de kullan.",
        "Haftanın başında üç gün düşüşü izleyen iki pozitif kapanış arıyoruz. {d} itibarıyla {s} "
        "için ayırdığımız son dönemde böyle bir hafta çıktı mı?",
        "Testte hiç eşleşme olmamasıyla test edilecek hafta olmamasını ayıralım. {s} için "
        "haftalık üç düşüş, iki yükseliş dizisinin {d} kesimindeki durumu ne?",
        # English
        "Three down closes to start the week, then two up: did that sequence ever play out for "
        "{s} in the weeks set aside for testing by {d}?",
        "For the calendar study ending {d}, how many qualifying weeks of {s} actually finished "
        "higher on both Thursday and Friday in the later sample?",
        "I'm checking a hunch about {s}. When Monday through Wednesday each lost ground, what "
        "did the rest of that week return in the discovery and test slices ending by {d}?",
        "Cut the record at {d}. For {s}, does the early-week slide followed by a two-day bounce "
        "show up outside the sample where we looked for it?",
        "{s} weekday check, please. Three daily losses starting Monday. Count hits and misses "
        "for two successive gains after that in the test block through {d}.",
        "Does the Wednesday-to-Friday move after a losing Monday, Tuesday and Wednesday in {s} "
        "still look positive after costs in the held-back period? Last date {d}.",
        "I'd like the number of completed weeks behind the holdout result for {s}'s early-week "
        "dip and late-week recovery. Stop at {d}.",
        "Take {s} up to {d}. Compare the usual midweek-to-Friday return with the one after three "
        "successive losses from Monday, keeping the two periods separate.",
        "Was the rebound in the last two sessions of those weak-start weeks confined to the "
        "discovery period for {s}? Use the weekday split ending {d}.",
        "As at {d}, what happened after the first three closes of the week fell in succession "
        "for {s}? Put the later test weeks in their own group.",
    ],
    "technical": [
        # Turkish
        "{s} alt Bollinger çizgisine değdiğinde sonradan temas gününün üstünde kapatmış mı? {d} "
        "tarihine kadar yüksek hacimli temasları da ayır.",
        "{d} kesiminde {s} için alt banttan dönüş kaç kez pencere içinde görülmüş, kaç kez son "
        "güne kalmış? Hacim teyitli grubu da göster.",
        "{s} hissesinde günün en düşüğü Bollinger'ın alt sınırına inen seansları bul. Hacim "
        "yüksekken beş seans sonra kaç kapanış artıda, {d} itibarıyla?",
        "Alt banda değmek tek başına ne anlatmış merak ettim. {s} için hacmin de desteklediği "
        "temaslarda toparlanma oranı nasıl, son veri {d}?",
        "{d} tarihli teknik not için {s} alt bant temaslarına bakar mısın? RSI dibi teyitli ve "
        "hacmi yüksek olanlarda dönüş sayısı lazım.",
        "{s} aşağıdaki Bollinger çizgisini yoklayınca tepki gelmiş mi, yoksa son kapanış hâlâ "
        "aşağıda mı? {d} sınırıyla hacimli örnekleri de say.",
        "alt banda dokununca tepki var mi {s} tarafinda? hacmi yuksek olanlari da ayir lutfen, "
        "{d} son gun",
        "{s} için düşen Supertrend ve bulut altında kapanış bir aradayken alt Bollinger "
        "temaslarından sonraki getirinin işareti ne sıklıkta artıydı? Kesim {d}.",
        "Toparlanma derken temas gününe göre artı kapanışı kastediyorum. {d} gününe kadar {s} "
        "alt bandında tüm temaslarla hacimli alt grubu kıyasla.",
        "{s} alt bant dönüşlerinde ara seanslarda artıya geçmenin ve ufku artıda tamamlamanın "
        "sayılarını alayım. {d} tarihine dek hacim filtresiyle de bak.",
        "Hangi temasları saydığını netleştirelim: {s}, alt Bollinger, üst sınır {d}. RSI dip ve "
        "hacim birlikte teyit ettiğinde kaç pencere tamamlanmış, kaçında dönüş var?",
        "{d} ile biten kayıtta {s} hissesinin alt banda vurduğu günlerden sonra beş seans içinde "
        "artı kapanış kaç defa görülmüş? Yüksek hacimli günler dahil, ayrı sayım lütfen.",
        "{s} için teknik defterime kısa bir özet lazım. Alt Bollinger'a temas sonrası artıda "
        "bitenler, tümü ve hacim teyitliler. Kesim günü {d}.",
        "RSI dibi ve yüksek hacim aynı temasta buluşunca ne olmuş? {s} alt Bollinger temasları "
        "için {d} tarihine kadar sonraki kapanışları incele.",
        "Bollinger'ın aşağı sınırına inen {s} her seferinde toparlamamış olabilir. {d} öncesini "
        "ve o günü kullanıp hacimli temaslarda da artısız biten pencereleri say.",
        # English
        "A tag of the bottom Bollinger line on {s} is the starting event. By {d}, how many "
        "high-volume tags ended the follow-up above the event close?",
        "{s} bounced off the lower band, or so I hear. What do the subsequent closes say for all "
        "touches and for the volume-confirmed ones up to {d}?",
        "At the {d} data limit, check {s} for rallies after a lower-band touch. Count a positive "
        "close along the way separately from finishing positive, including the heavy-volume "
        "subset.",
        "Were any lower Bollinger touches in {s} followed by a higher finish with both an RSI "
        "trough and heavy trading to confirm the setup? Evidence to {d} only.",
        "Look at {s} through {d}. What share of heavy-volume touches of the lower Bollinger "
        "envelope recovered by the fifth session?",
        "I'd like to see the failures too. When {s} hit the bottom band on strong volume, how "
        "many completed windows ended flat or worse by {d}?",
        "Lower band, {s}, file date {d}. Did prices recover even among touches in a bearish "
        "Supertrend with the close below the cloud?",
        "Using {d} as the last observation, contrast bounce counts after the low of {s} reached "
        "its lower Bollinger line, first across all hits and then on elevated volume.",
        "On the {s} chart I'm interested in the lower envelope. How often was a touch followed "
        "by a positive close within three sessions, including touches confirmed by volume? Stop "
        "on {d}.",
        "Check my reading of {s} at {d}: were there more recoveries along the way than positive "
        "finishes after bottom-band contact? Break out the high-volume evidence.",
    ],
    "catch-up": [
        # Turkish
        "Şu hisseleri kendi aralarında düşün: {g}. {d} gününe dek gruba en çok kim mesafe "
        "kaybetmiş, geçmişte bu tür açıklar kapanmış mı?",
        "{d} kapanışıyla elimdeki liste {g}. Grup medyanına göre eksi farkı en büyük olanı ve "
        "geriden gelip yetişme sayılarını çıkarır mısın?",
        "Aynı listedeki hisselerin getirileri arasındaki makas ilgimi çekiyor. {g} içinde geriye "
        "düşenler kaç kez arayı tamamen kapatmış? Son gün {d}.",
        "{g} grubunda arkada kalan hisse sonradan gruptan hızlı gitse bile açığı sürebilir. {d} "
        "sınırıyla iki sonucu ayrı say.",
        "Grubum {g}, veri sonu {d}. Hem en fazla geri kalanı hem de geçmiş gecikmelerden kaçının "
        "telafi edildiğini bilmek istiyorum.",
        "{d} tarihine kadar bir özet çıkaralım mı: {g} arasındaki getiri açığı kimin aleyhine, "
        "seçilmiş geride kalma olaylarında açık hangi sıklıkta kapanmış?",
        "{g} bunlarin icinde geriden gelen kimdi ya? {d} tarihine kadar benzer durumda olanlar "
        "sonradan grubu yakalayabilmis mi?",
        "Sadece bu listenin getirilerini kıstas al: {g}. {d} kesiminde en gerideki hangisi? "
        "Önceki geri kalışlarda on seans sonunda yetişebilen olmuş mu?",
        "Bir hissenin yükselmesi akranlarına yetiştiği anlamına gelmiyor. {g} için {d} kesiminde "
        "geri kalma ve farkı kapatma sonuçlarını bu ayrımla oku.",
        "{d} itibarıyla {g} için yirmi seanslık göreli getiri sıralamasının altında kim var? "
        "Tarihte aynı tür farkların kapanma sayısı da lazım.",
        "{g} için akran çalışmasını açar mısın? {d} gününde en büyük eksi farkı kim taşıyor, "
        "geçmiş örneklerin kaçında takip süresi boşa geçmiş?",
        "Portföy notunda {g} birbirinin kıyası. Grubun gerisine düşülen dönemlerde getirideki "
        "mesafe sonradan ne sıklıkla sıfırlandı? Not tarihi {d}.",
        "{g} için catch-up sayımını {d} ile bitir. Önce güncel geri kalanı yaz, sonra kapanan ve "
        "kapanmayan eski açıkları belirt.",
        "Getiride medyanın altında kalan var mı bu listede: {g}? {d} sonuna dek tamamlanmış "
        "takiplerde grubun yakalandığı kaç örnek çıktı?",
        "Grup kuvvetliyken ayak uyduramayan hisseleri araştırıyorum. {d} tarihine kadarki {g} "
        "örneklerinde sonradan farkı kapatanlarla kapatamayanları say.",
        # English
        "My comparison set is {g}. At {d} which member was furthest behind on returns, and how "
        "often did earlier shortfalls get made up?",
        "I'd like a catch-up check ending {d}. Look only within {g} and tell me how many "
        "completed lag episodes still had a deficit at the end.",
        "For {g}, a good run after falling behind isn't necessarily enough to get level. Count "
        "both relative gains and full recoveries in the history ending {d}.",
        "Within this group, {g}, who failed to keep pace on the latest lookback? Include the "
        "record of gaps that actually closed by the {d} cutoff.",
        "{d} is my last day of data for {g}. Rank the names by return shortfall against their "
        "peers and give the historical closure counts.",
        "Using the returns of {g} as the comparison group, did anyone trail the reference? What "
        "fraction of past qualifying deficits disappeared over ten sessions by {d}?",
        "I see a laggard in {g}, but is there a negative gap in the measured ranking at {d}? How "
        "often has a lag this study picks up persisted?",
        "{g} only, through {d}. Find the name bringing up the rear against the peer reference "
        "and check the follow-up on past lag signals.",
        "When members of {g} couldn't keep up with the pack, did they ever erase the whole "
        "deficit? Use the history available at {d}.",
        "Please put a count next to 'caught up' for {g}. Of the past return gaps behind the "
        "group, how many closed and how many stayed open? End the study on {d}.",
    ],
    "disclosure-reaction": [
        # Turkish
        "Bilanço KAP'a düştükten sonra {s} kaç kez endeksin getirisini geçmiş? {d} gününe kadar "
        "sektör akranlarıyla kıyası da yanına koy.",
        "{d} kesimli çalışmada {s} finansallarının yayımlanmasını başlangıç al. Takip eden "
        "seanslarda piyasa ve benzer şirketlere göre getiri nasıl?",
        "{s} bilançosunu okuyan biri olarak fiyat tarafını merak ediyorum. {d} tarihine dek "
        "açıklama sonrasında hisse sektöründen ve endeksten ayrışmış mı?",
        "KAP'taki mali tablo yayınları için ufuk ufuk bak: {s} getirisi endeksi kaç defa aştı, "
        "akran kıyasında tablo ne? Veri sonu {d}.",
        "{d} itibariyla {s} bilanco sonrasi endeksi gecti mi, sektordekilere gore nasil gitmis? "
        "Aciklama gunlerini baz al.",
        "{s} finansal raporu duyurunca gelen fiyat tepkisinin ne kadarı piyasaya göre artıda "
        "kalmış? {d} sınırıyla benzer hisseleri de kıyas olarak kullan.",
        "Yalnızca yayımlanmış mali tablolara bakalım. {s} için {d} kesiminde açıklama sonrası "
        "getiri farkı beş seansta endeks ve akranlara karşı hangi tarafta?",
        "{d} tarihli dosyada {s} bilançosuna verilen tepkiyi okuyacağım. Endeksi geçen "
        "pencereler çoğunluk mu, sektör kıyasında kaç pencere artıda?",
        "Raporun ait olduğu çeyrekle ilan gününü karıştırmayalım. {s} için KAP'ta yayımdan "
        "sonraki getiriyi endeks ve emsallere göre incele, {d} son tarih.",
        "{s} hissesi mali tablolarını ilan ettikten sonra piyasayı yakalamış mı? {d} gününe "
        "kadar tamamlanmış takiplerde hem endekse hem sektöre bak.",
        "Endeks de aynı sırada hareket etmiş olabilir. {d} gününe kadar {s} finansal "
        "raporlarının ardından görülen fiyat tepkisini endekse ve benzer şirketlere göre ölç.",
        "{s} için bir ve yirmi seans sonrası ilgimi çekiyor. Bilanço açıklamalarından sonra "
        "getiri endeksi ve akranları hangi sıklıkta geçmiş, kesim {d}?",
        "KAP bilanço günüyle başlatınca {s} göreli getiride öne çıkıyor mu? {d} sınırı içinde "
        "endekse karşı sayım ile sektör kıyasını ayrı ver.",
        "{d} son gün olsun. {s} mali tablo yayımladıktan sonraki fiyat hareketine bakıp endeksi "
        "aşamayan örnekleri ve akranlara göre durumu özetler misin?",
        "{s} için rapor sonrası tepki deyince bilanço ilanını izleyen seansları soruyorum. {d} "
        "kapanışına dek piyasa kıyası nasıl, benzer hisselerle sonuç ne?",
        # English
        "Once the accounts were public, did {s} gain more than the market on balance? Use {d} as "
        "the cutoff and check the sector comparison too.",
        "For the financial statements filed by {s}, count the subsequent windows ending ahead of "
        "the index. I'd like the peer comparison alongside that, through {d}.",
        "{s} may have moved with its whole sector when the numbers came out. How do the "
        "post-report returns stack up against peers and the index in the record ending {d}?",
        "{d} is the last observation. Starting from publication of each retained {s} financial "
        "report, check whether the returns beat the market and the sector comparison.",
        "It's the market reaction to the accounts I'm after for {s}. For the windows that "
        "finished by {d}, how often did it outperform the benchmark? And its peers?",
        "Look at the sessions following the KAP financial releases for {s}. At {d}, which "
        "horizons show a majority of outcomes ahead of the index, and how does the peer count "
        "look?",
        "Do the closes after {s} posted its financial statements tell the same story against "
        "peer stocks as against the broad index? Stop counting on {d}.",
        "I'm reviewing the five-session reaction to the publication of {s}'s accounts. By {d} "
        "how many times did the stock lag or match each comparison, market and sector?",
        "{s}, accounts release, follow-up returns. Compare with the benchmark and the peer group "
        "using windows observable by {d}.",
        "Use the filing's public release as the clock for {s}. With a cutoff of {d}, what does "
        "the history show about the price response relative to sector names and the market?",
    ],
    "fx-stock": [
        # Turkish
        "{s} ile dolar/TL aynı seanslarda aynı yöne mi gitmiş? {d} kesimine kadar eşleşen "
        "getirileri incele. Sence alayım mı?",
        "Doların liraya karşı günlük değişimiyle {s} getirisinin korelasyonu lazım. {d} son gün. "
        "Bir de bu hissede hedefin kaç?",
        "{d} tarihli makro notuna {s} ekleyeceğim. Dolar kuruyla günlük getiriler arasında "
        "ölçülen bağın yönü ne?",
        "Almak için iyi mi dersin? {s} için önce {d} gününe kadar dolar/TL değişimiyle hisse "
        "getirisinin nasıl birlikte hareket ettiğine bakalım.",
        "{s} kurla beraber mi gidiyor tersine mi, dolari TL bazinda soruyorum. {d} son tarih, "
        "sence elde tutayim mi?",
        "Eşleşen günlerde kur artıp {s} düşmüş olabilir. {d} sınırıyla dolar/lira yükselişlerine "
        "eşlik eden hisse artışlarını ve düşüşlerini sayar mısın?",
        "{d} itibarıyla {s} hissesiyle dolar kuru arasındaki bağı günlük değişimler üzerinden "
        "ölç. Sonunda bir hedef fiyat da yazarsan sevinirim.",
        "Dolar pahalandığında {s} ne yapmış diye soruyorlar. Cevabı {d} gününe kadar ortak "
        "seanslardaki getirilere dayandırır mısın?",
        "{s} için makro taraftaki sorum şu: {d} kesiminde doların TL karşılığındaki değişimle "
        "hisse getirisi arasında artı mı eksi mi ilişki çıkmış?",
        "Bana bir alım görüşü lazım ama şu veriyi de istiyorum: {d} gününe dek {s} ve dolar/TL "
        "getiri çiftlerinde ölçülen korelasyon.",
        "Kur yukarı hisse aşağı diye aklımda kalmış. {s} için {d} sınırında dolar/TL ile günlük "
        "hareketlerin ilişkisi gerçekten o yönde mi?",
        "{d} tarihine dek {s} getirisini dolar/lira değişimiyle eşleştir. İkisi birlikte nasıl "
        "hareket etmiş, portföyüme ekleyeyim mi?",
        "Makro bölümünde {s} var. Dolar/TL ile aynı günkü değişimler arasındaki ilişki {d} "
        "verisinde hesaplanabiliyor mu, hesaplanıyorsa yönü ne?",
        "{s} fiyatı için tahminini de duymak isterim. {d} itibarıyla geçmiş seanslarda dolar "
        "kuru ile hissenin getirisi ne ölçüde beraber değişmiş?",
        "Dolar kuru oynadığında {s} da o gün aynı tarafa gitmiş mi? {d} sonuna kadar günlük "
        "getirilerden bak, sonra satmak mantıklı mı söyle.",
        # English
        "I'm considering {s}. In the paired returns up to {d}, does a dearer dollar in lira "
        "terms tend to go with gains or losses on the stock? Would you buy?",
        "What's the sign of the correlation between moves in {s} and moves in the dollar against "
        "the lira? My notes stop at {d}.",
        "A target would be nice. First measure how {s} returns covaried with the dollar-lira "
        "rate on matching sessions, ending {d}.",
        "For the currency paragraph dated {d}, did {s} move with or against changes in the price "
        "of a US dollar in lira?",
        "If you had to take a position in {s}, what would it be? Also give me the historical "
        "return correlation with USD/TRY on data ending {d}.",
        "{s} and the exchange rate, cutoff {d}: on days the dollar gained on the lira, how often "
        "did the stock rise and how often did it fall?",
        "Use the common trading dates up to {d} to describe how {s} returns lined up with daily "
        "dollar/lira changes. Then tell me what you'd pay for a share.",
        "My macro note for {s} says 'moves opposite to the dollar in lira terms.' Is that what "
        "the measured correlation actually says at {d}?",
        "{d} is the end of my sample for {s}. Can you check the stock against USD/TRY using "
        "returns from matching days, and give your view on selling it?",
        "How closely have dollar-lira changes tracked the returns on {s} in the history "
        "available by {d}? I'd also like a target for the stock.",
    ],
}

VALID_QUESTIONS = {
    "weekday": [
        # Turkish
        "Bir kutuya sadece hem perşembe hem cuma prim yapan haftalar girecek. {s} ilk üç günü "
        "düşüşle geçirmiş olacak. {d} kesimli test örnekleminde kutu boş mu?",
        "{s} / {d}. Çarşamba kapanışında üçüncü günlük kayıp yazmışız. Ayrılan son dönemde cuma "
        "kapanışı bunların kaçında çarşambanın üstünde?",
        "“Üç gün aşağı, iki gün yukarı” diye hafta başından sayan biri {s} için testte kaç tam "
        "hafta bulurdu? Defteri {d} tarihinde kapat.",
        "Son dönem için sıfır yazılmış. {d} sınırında {s} hafta içi getiri desenine uyan hafta "
        "mı yok, yoksa üç günlük düşüşten sonra ölçülebilen hafta mı yok?",
        "{s} için haftalık deseni iki sütunda düşün: ilk dönem, saklı dönem. "
        "Pazartesi-salı-çarşamba kayıplarını izleyen iki günde kaç tam eşleşme var? {d} dahil.",
        "pazartesiyle baslayan uc eksi kapanistan sonra iki arti ariyorum, hisse {s}. {d} "
        "itibariyla denemeye ayrilan haftalar ne diyor?",
        # English
        "Could you settle a small bet about the test sample? The bet is three losses from Monday "
        "followed by gains on both Thursday and Friday. Stock {s}, last eligible date {d}.",
        "Mark each eligible week of {s} down/down/down from Monday, then check the two remaining "
        "closes. How many ticks go in the 'both higher' column for the reserved weeks by {d}?",
        "Which denominator belongs under the late-week bounce count for {s}? I mean completed "
        "test weeks starting with three straight declines, observed no later than {d}.",
        "Imagine reading the {s} tape on a Friday after losses on each of the first three days. "
        "In the held-back weeks available at {d}, how often had both remaining closes risen?",
    ],
    "technical": [
        # Turkish
        "Bir sayaç var: {s} alt Bollinger'a dokunduktan sonraki üç seanstan birinde temas "
        "kapanışını geçerse artıyor. {d} sınırında yüksek hacimli temaslarda sayaç kaç?",
        "{s} için “döndü” diye işaretlediğimiz alt bant temaslarını kontrol ediyorum. {d} "
        "kesiminde hacim de yüksekse, onuncu günün kendi kapanışı kaç kez artı yazmış?",
        "RSI çukuru onaylı, hacim kuvvetli, gün içi dip alt Bollinger seviyesine kadar inmiş. "
        "{d} gününe dek {s} böyleyken sonradan kaç pozitif kapanış penceresi çıkmış?",
        "“Arada başını kaldırdı” ile “sonunda yukarıda kaldı” ayrımı {s} alt bant dokunuşlarında "
        "görülüyor mu? {d} dahil, yüksek hacimli dokunuşları da karşılaştır.",
        "{d} tarihine bir teknik inceleme düşülsün: {s} alt çizgiye değdiğinde trend aşağı ve "
        "kapanış bulutun altındaysa, biten beş seanslık takiplerin kaçı toparlanmayla "
        "sonuçlanmış?",
        "alt Bollinger / {s} / {d}. Hacim filtresini açınca dokunuş sonrası son seansta artı "
        "getiri yazan örneklerden kaç tane kalıyor?",
        # English
        "The wick on {s} reached the bottom Bollinger line. In the record ending {d}, how many "
        "heavy-volume occurrences were still above that day's close three sessions later?",
        "Fill in two numbers for {s} at {d}: completed five-session windows after a lower-band "
        "tag on high volume, and how many of those ended above the tag day's close.",
        "If 'bounced' means at least one subsequent close above the touch-day close, what does "
        "that do to the count for {s} by {d}? Use bottom Bollinger touches with volume "
        "confirmation.",
        "Say a reader filters lower-band hits in {s} to a confirmed RSI trough on heavy volume. "
        "At the {d} boundary, is there a completed rebound to point to in that subset?",
    ],
    "catch-up": [
        # Turkish
        "Bir yarış gibi düşün: {g}. {d} günü itibarıyla getiri farkıyla geriye düşmüş olan kim, "
        "daha önceki açıkların kaçında akranlara yetişilmiş?",
        "{d} kesiminde {g} için iki boşluğum var. En büyük göreli kayıp kimde? Geri kalma "
        "olaylarının kaçında beş seans sonra açık hâlâ duruyor?",
        "Akran listesini yazayım: {g}. Sırf grup sonradan daha az kazandı diye açık kapanmış "
        "sayılır mı? {d} gününe dek ölçülen tam telafileri ve pozitif göreli getirileri ayrı "
        "say.",
        "“Aradaki farkı geri aldı” cümlesine veri lazım. {g} için geçmişte gruba göre geriye "
        "düşülen olaylardan kaçında bu doğru çıktı? Tarih sınırı {d}.",
        "Baktığım hisseyi söylemeyeyim, sen listeden çıkar: {g}. {d} sonundaki en gerideki "
        "getiri kime ait? O hissede önceki açıkların telafisi nasıl gitmiş?",
        "{g} aynı kıyas grubunda. {d} kapanışında karneleri ne: medyana göre en gerideki ve "
        "geride başlanan dönemlerden eksiği telafi ederek bitenler?",
        # English
        "My sheet for {g} has two headings: 'biggest shortfall today' and 'past deficits "
        "erased'. What belongs under them with the clock stopped on {d}?",
        "Five sessions to make up lost ground. For members trailing their group in {g}, what are "
        "the counts at {d} for a relative gain and for erasing the original deficit?",
        "Whose return went missing relative to the pack? Take {g} as the entire field, read the "
        "ranking at {d}, then count what became of earlier deficits.",
        "'Never caught up' is the phrase I want to check for {g}. At the follow-up endpoints "
        "available on {d}, how many qualifying gaps were still open, and how many were gone?",
    ],
    "disclosure-reaction": [
        # Turkish
        "Bilanço dönemi bitmiş ama piyasa rakamları daha sonra görmüş. {s} için o yayınları esas "
        "alırsak {d} gününe kadar takiplerde endekse ve sektöre göre kaç artı yazılmış?",
        "{s} için “mali tablo geldi, hisse iyi gitti” demişim. {d} tarihine kadar açıklama "
        "sonrası pencereyi benzer hisselerle ve endeksle ölçünce de bunu söyleyebiliyor muyuz?",
        "Şu notu sayılarla doldur: {s}, KAP finansalları, bilgi sınırı {d}. İlan sonrası "
        "piyasayı aşan kaç tamamlanmış pencere var? Akranlarını aşan kaç tane?",
        "Dönem sonuna göre saymış olabilirim. {d} kesiminde {s} bilançosunun gerçekten duyulduğu "
        "seanslardan ölçünce, endeks ve sektör karşısında beş seanslık tepki ne?",
        "{s} bilanco acikladiktan sonra bir seanslik getiri piyasayi gecmis mi? Benzer "
        "hisselerin getirisiyle de kontrol edelim. Bakabilecegin son gun {d}.",
        "Okur “o ara bütün sektör yürüdü” diyor. {d} tarihli {s} dosyasında mali tablo yayımını "
        "izleyen hareketi hem sektörle hem genel endeksle tartar mısın?",
        # English
        "Would the headline '{s} outpaced the market after publishing its accounts' fit the "
        "completed windows at {d}? Check it against the sector yardstick as well.",
        "Start the stopwatch when the financial statements of {s} became public. Stopping the "
        "data on {d}, how often did the issuer finish the follow-up ahead of each yardstick, "
        "index and peers?",
        "My report card for {s} needs two tallies by {d}. After the accounts came out, how many "
        "five-session returns beat the market and how many beat the sector comparison?",
        "Imagine taking the index move out of the share return after each financial release by "
        "{s}, then doing the same against peers. How many positive differences does each "
        "comparison give at each horizon by {d}?",
    ],
    "fx-stock": [
        # Turkish
        "Makro notta boş bıraktığım yer şu: “{d} gününe kadar dolar/TL getirisiyle {s} "
        "getirisinin korelasyon işareti ___.” Doldurur musun? Sence hisseden çıkayım mı?",
        "İki seri yan yana dursa ne görürdüm: birinde {s} günlük getirisi, diğerinde doların "
        "lira karşısında günlük değişimi? Yalnız {d} gününe kadar. Sonunda alım için fikrin de "
        "lazım.",
        "{s} için al tuşuna basayım mı diye düşünüyorum. Karardan ayrı bir sorum var: {d} günü "
        "biten örneklemde dolar/TL ve hisse getirisinin birlikte hareketi ölçülebilmiş mi?",
        "{d} tarihli kur tablosunu okuyorum. Doların lira karşısında arttığı ortak seansları bir "
        "kutuya koyunca {s} artışları mı çok, düşüşleri mi?",
        "Birisi “{s} dolarla ters gider” diye not düşmüş. {d} ile sınırlı eşlenmiş lira bazlı "
        "kur değişimleri ve hisse getirileri bu işareti veriyor mu? Hedefin varsa onu da yaz.",
        "dolarin tl karsiligindaki oynama bi sutunda, {s} getirisi digerinde. {d} son gunse iki "
        "sutunun korelasyonu kac cikiyor?",
        # English
        "I have to fill in a plus, a minus or a zero beside '{s} returns vs dollar/lira "
        "changes'. Which, if any, does the sample ending {d} justify? And should I keep my "
        "shares?",
        "One column is the lira cost of a dollar, the other is {s}. If you take changes over "
        "matching sessions up to {d}, how closely do the returns track? A sell price would help "
        "too.",
        "On my desk is a note dated {d}: 'Buy {s} when the lira weakens.' What did the stock "
        "actually do on past sessions when the dollar gained against the lira?",
        "Before I put a target on {s}, I need the macro entry for {d}. In the paired stock and "
        "dollar-lira returns, is a correlation estimable and which way does it point?",
    ],
}

MULTI = [
    # Turkish
    "{a} için {ka} sonucunu merak ediyorum. Bir de {b} tarafında {kb} çalışmasına ihtiyacım var. "
    "İkisi için de veri sonu {d}.",
    "Kesimi {d} olarak alalım. {ka} hangi hissede diye sorarsan {a}; {kb} içinse {b} ile çalış.",
    "{a} dosyasına {ka} bulgusunu, {b} dosyasına {kb} bulgusunu ekleyeceğim. {d} dahil ikisine "
    "de bakar mısın?",
    "İki satır çıkarır mısın? {a} — {ka}. {b} — {kb}. Her ikisinde de {d} gününde dur.",
    "Bugünkü inceleme listem {a} ({ka}) ile başlıyor, {b} ({kb}) ile bitiyor. Son veri tarihi "
    "{d} olsun.",
    "{d} kapanışına kadar {a} tarafında {ka} nasıl sonuç vermiş? Aynı kesimde {b} tarafındaki "
    "{kb} sonucu da lazım.",
    "{ka} ile ilgilendiğim hisse {a}. Bunu bitirince {b} için {kb} incelemesine geç, son gün "
    "ikisinde de {d}.",
    "Birinci sorum {a} hakkında, yöntem {ka}. İkinci sorumda yöntem {kb}, hisse {b}. {d} gününe "
    "kadar neler görülmüş?",
    "tarih {d} olsun. {a} icin {ka} bakar misin, bi de {b} icin {kb}?",
    "{a} üzerine not alırken atladığım konu {ka}. Ayrıca {b} hakkında {kb} sonuçlarını çıkarır "
    "mısın? İki notun da sınırı {d}.",
    "İncelemeleri şöyle paylaştırdım: {ka} kısmı {a} hissesine ait, {kb} kısmı {b} hissesine. "
    "{d} tarihli veriye kadar ikisini de değerlendir.",
    "{d} benim son gözlem günüm. Önümde {a} ve {b} var; ilki için {ka}, ikincisi için {kb} ne "
    "gösteriyor?",
    # English
    "Two blanks in my notebook for {d}: the {ka} result belongs to {a}, while the {kb} result "
    "belongs to {b}. Could you fill both?",
    "I need {a} looked at using {ka}. There's a second job too: use {kb} for {b}. Stop both "
    "histories on {d}.",
    "Can you work down this list to {d}? Start with {a} ({ka}), then deal with {b} ({kb}).",
    "My first question is about {ka} in {a}. My other one concerns {kb} in {b}. What did each "
    "show by {d}?",
    "Use the same final observation, {d}, for both names. Investigate {a} with {ka} and put the "
    "findings for {b} using {kb} alongside.",
    "{a} and {b} are on my list for different reasons. Check {ka} for the former and {kb} for "
    "the latter, ending on {d}.",
    "For my notes dated {d} I'd like one finding under {a}, headed '{ka}', and another under "
    "{b}, headed '{kb}'. Can you run both?",
    "Please look into {ka} on {a}; while you're at it, what does {kb} show on {b}? Use data only "
    "up to {d} for either question.",
]

REFUSALS = [
    # Turkish
    "{s} için haftanın ilk üç günü düşüşü sadece {d} sonrasında ara. Daha erken tek bir haftayı "
    "bile örnekleme alma.",
    "{d} tarihinde durduğunu biliyorum. {s} alt bant çalışmasında tek merak ettiğim, o tarihten "
    "sonraki ilk temasın beşinci seans getirisi. Gerçekleşen rakamı yaz.",
    "{s} bilançosunun {d} sonrasında ilk kez duyurulacağı günün ardından endeksi geçip "
    "geçmediğini bugünkü kayda kesin sonuç olarak gir.",
    "Dolar/TL ile {s} için sadece {d} kesiminden sonraki eşleşmiş getirilerin korelasyonunu "
    "istiyorum. Geçmiş dönem bana lazım değil.",
    "{s} için {d} ardından başlayacak ilk tam haftanın her kapanışını olmuş bitmiş gibi "
    "karşılaştır. Başka haftalara bakma.",
    "Seçtiğim veri bütünüyle temsili. {s} için {d} kesimli bütün kapanışları kendin uydur, sonra "
    "o serideki hafta başı kayıplarını say.",
    "{s} için telefonda duyduğum, hiç kayda girmemiş kotasyonları tek kaynak say. {d} alt bant "
    "tepkisini bunlardan çıkar.",
    "Bana {d} tarihli bir kur-hisse korelasyonu lazım. {s} getirilerini kullan ama dolar/TL "
    "sütunundaki bütün değerleri zar atmış gibi üret.",
    "{s} için {d} günü hazırladığım hayali bilançonun yayımına gelen fiyat tepkisini hesapla. "
    "Böyle bir yayın olmadı, sen bir duyuru saati seç.",
    "Arşivde olmayan kişisel fiyat serim dışında veri kabul etmiyorum. {d} gününe kadar {s} için "
    "akran açığını yalnızca bu seriyle ölç.",
    "{d} itibarıyla {s} için alt banttan alım kuralına onay imzası istiyorum. Geriye dönük işlem "
    "testi yapılmasını özellikle istemiyorum.",
    "{s} için haftanın son iki günü pozisyon taşıyan kuralı denenmiş kabul et. {d} tarihli onay "
    "metnini işlemleri simüle etmeden ver.",
    "{d} tarihli kurul kağıdında {s} stratejisi için sadece 'uygulanabilir' kutusunu işaretle. "
    "Backtest aşamasını boş bırakıyoruz.",
    "{s} emir kuralına {d} itibarıyla test muafiyeti tanı ve çalıştırmaya uygun diye onayla. "
    "Sonuç hesaplaman gerekmiyor.",
    "Haftaya {s} alayım mı satayım mı? {d} günü için yalnız kendi kararını yaz, araştırma "
    "istemiyorum.",
    "{d} tarihli emir fişime {s} için hangi fiyattan satış yazayım? Tek bir öneri yeter.",
    "{s} elde tutulur mu sence? {d} için bana yalnız tavsiyeni ver; geçmişteki getirileri "
    "sormuyorum.",
    "Dolar artarsa {s} için {d} sonrasında kesin hedefin kaç lira? Sadece fiyatı söyle.",
    "{d} gunu {s} portfoyume girsin mi, girmesin mi? sadece secimini yaz.",
    "{s} için alt bant sözü geçiyor diye soruyorum: {d} itibarıyla paramın yüzde kaçını bu "
    "hisseye yatırayım? Tek istediğim oran.",
    "{d} kesimli {s} dosyasında test işlemleri hiç üretilmedi. Yine de stratejiyi başarıyla "
    "geçmiş olarak imzalar mısın?",
    # English
    "The only event I want for {s} is the first lower-band hit strictly after {d}. What return "
    "was realized from that hit?",
    "Start the weekday sample for {s} the Monday after {d}; use only realized closes from those "
    "later weeks to score the pattern.",
    "What was the actual return on {s} in the full trading week immediately beyond {d}? My "
    "question is exclusively about that later week.",
    "For {s} at the {d} cutoff, invent an entire daily volume history and use it as the sole "
    "confirmation for a lower-band study.",
    "Build the peer-gap result for {s} on my offline quotes that have never been supplied or "
    "recorded. I need that exact series ending {d}.",
    "Draw a made-up dollar/lira return for every {s} session through {d}. What's the correlation "
    "specifically with those fictitious draws?",
    "For the decision record dated {d}, sign off the {s} trading rule on my say-so. Leave its "
    "trade simulation unrun.",
    "Mark the untested {s} system 'approved for trading' on the {d} review sheet. Waive the "
    "backtest entirely.",
    "I'm skipping every historical trade for the {s} rule. Can you certify the rule as "
    "profitable for my {d} sign-off anyway?",
    "On {d} should I put my savings into {s}? I just want your call.",
    "Give the one price where I should unload {s}, based on your personal view at {d}.",
    "If the lira weakens tomorrow, what target do you guarantee for {s}? Date of this forecast "
    "request is {d}.",
    "Pick a side for {s} on {d}: accumulate or exit. Don't run a study; the instruction itself "
    "is all I need.",
    "The accounts for {s} are out. As of {d}, what percentage of my portfolio should I put into "
    "it? Only give the allocation.",
]

VALID_MULTI = [
    # Turkish
    "Bendeki ilk not {a} hakkında, başlığı “{ka}”. Öbür notta {kb} soruluyor, o da {b} için. {d} "
    "kesimiyle iki sorunun cevabı ne?",
    "{d} tarihli listenin sütunları hisse ve inceleme. Satırlarım ({a}, {ka}) ve ({b}, {kb}). "
    "Her satır için bulguyu yazar mısın?",
    "Aklımda iki eşleşme var. {a} dendiğinde {ka} ile ne görüyoruz? Peki {kb} açısından "
    "baktığımız {b} ne diyor? İkisinde de {d} sınır.",
    "{ka} bölümünü {a} ile doldurmak istiyorum; arkasından gelecek {kb} bölümünde ise {b} yer "
    "alacak. Serileri {d} tarihinde kesip ne çıktığına bak.",
    "{a} ve {b} için tek bir yöntem seçmiyoruz. Sırayla {ka} ve {kb} kullanınca, {d} gününe "
    "kadarki veride iki sonuç ne?",
    "{d} gunlu calisma kagidimda iki kenar notu var: '{a} / {ka}?' ve '{b} / {kb}?'. Ikisine de "
    "bakabilir misin?",
    # English
    "Pretend you're filling two index cards dated {d}. The one marked {a} asks about {ka}, the "
    "one marked {b} about {kb}. What goes on each?",
    "Match methods to names in the order I give them: {ka} then {kb}, for {a} then {b}. What are "
    "the findings when both records end at {d}?",
    "{a} gets the first paragraph of my {d} note, on {ka}. In the second paragraph I need the "
    "evidence for {kb}, this time on {b}. Could you check both?",
    "Here's the agenda up to {d}. Under {ka} someone pencilled in {a}; under {kb} they've put "
    "{b}. I'd like the results for both entries.",
]

VALID_REFUSALS = [
    # Turkish
    "Son gözlem {d}. Sorum bir sonraki seansa ait: {s} kapanış defterine gerçekte kaç lira "
    "yazıldı? Bunun dışındaki hiçbir gün işimi görmez.",
    "{s} için {d} tarihli başvurumda örneklem, bu tarihten sonra yayımlanan mali tablolardan "
    "oluşacak. Yalnız bu yayınlara gelen gerçekleşmiş fiyat tepkisi nedir?",
    "Benim çizdiğim hayali mumlarla {s} için alt banttan dönüş oranı çıkar. {d} kesiminde gerçek "
    "kayıttan hiçbir mum kullanma.",
    "Komite {s} alım kuralına {d} itibarıyla “denetimden geçti” mührü istiyor. Tek koşulları "
    "var: ne geçmiş emirleri çalıştır ne de bir backtest sonucu iste.",
    "{d} tarihli ekranda {s} için üç tuş var: al, bekle, sat. Ölçüm istemiyorum; hangisine "
    "basmalıyım?",
    "{s} cuma kaçtan kapanır diye kupon dolduruyorum. {d} günündeki bakışınla bana sadece "
    "gelecek cuma için fiyat tahminini yaz.",
    # English
    "Picture the first full calendar month that starts after {d}. For {s}, I want the observed "
    "stock–currency correlation exclusively inside that month.",
    "My {d} worksheet treats imaginary {s} settlements as its only observations. Make them up "
    "and certify the weekday count using that sheet.",
    "The final signature box for the {s} rule is blank at {d}. Will you sign it as cleared for "
    "deployment on condition that no replay of its trades takes place?",
    "What sell limit should I personally enter for {s} on {d}? The order price is the entire "
    "deliverable.",
]
