# Design notes

## Step 1 · Nega avval dizayn?

Mehmonxonada bron jadvali bitta, lekin unga ikki joydan kirish bor: veb-sayt
va qabulxona. Dushanba kuni Maya R7 xonani 12–14 noyabrga veb-saytda band
qildi. Xuddi shu payt qabulxonachi jadvalga qarab R7 ni bo'sh deb o'ylab,
uni Omarga 13–15 noyabrga va'da qildi. Natijada 13-kuni ikki mehmon bitta
xonaga keldi.

Bu xato kod yozilmaganidan emas, qoida aniq belgilanmaganidan kelib chiqdi:
"bitta xona, bitta kecha, ko'pi bilan bitta mehmon".

Dasturchilar avval chizadi, chunki:
1. Xatoni diagrammada topish va tuzatish kodga qaraganda arzon.
2. Hamma (qabulxona, veb-sayt, menejer) bir xil rasmga qarab kelishadi.
3. Muhim qoidalar kod yozishdan oldin aniq yoziladi va keyin tekshiriladi.


## Step 3 · Use case diagrammasi

Aktorlar: Guest (veb-saytda band qiladi) va Receptionist (telefon yoki
kelgan mehmon uchun ishlaydi). Use case'lar: Search free rooms, Book a room,
Cancel a booking, View a booking.

To'qnashuvni rad etish (R3) alohida use case emas, chunki foydalanuvchi uni
tanlamaydi: tizim har bir bronni avtomatik tekshiradi. U "Book a room" ning
ichki qoidasi.


## Step 4 · Class diagrammasi

Klasslar: Room, Booking, BookingService.

Mehmon uchun alohida klass yo'q, chunki 1-versiyada faqat ismi kerak va u
Booking ichida guest_name sifatida saqlanadi.

Sanalar kesishishini tekshirish (overlaps) Booking ichida turadi, chunki
sanalar bronning o'z ma'lumoti. Ikki oraliq kesishadi, agar
yangi_kirish < eski_chiqish va eski_kirish < yangi_chiqish. Chiqish kuni
band hisoblanmaydi, shuning uchun tengsizlik qat'iy (<).

Bekor qilingan bron o'chirilmaydi, holati Cancelled bo'ladi. To'qnashuvni
tekshirishda faqat Confirmed bronlar hisobga olinadi.

BookingService bitta umumiy ro'yxatni saqlaydi, shuning uchun veb-sayt va
qabulxona bir xil javob oladi.


## Step 5 · Sequence diagrammalari

Book: klient faqat BookingService bilan gaplashadi. Service shu xonaning
har bir Confirmed broni uchun overlaps() ni so'raydi. Kesishish bo'lsa None
(Unavailable) qaytadi (R3), aks holda yangi Booking yaratilib ro'yxatga
qo'shiladi va klientga qaytariladi.

Cancel: service bronni id bo'yicha topadi. Topilmasa yoki allaqachon
Cancelled bo'lsa False qaytaradi, aks holda Booking.cancel() ni chaqiradi
va True qaytaradi.

Kuzatuv: book da tekshirish va qo'shish alohida bosqichlar. Ikki so'rov
shu ikki bosqich orasida bir vaqtda kelsa, ikkalasi ham tekshiruvdan
o'tib ketishi mumkin. Buni Step 8 da sinab ko'ramiz.

## Step 6 · Activity diagrammasi

Bron to'rtta qarordan o'tadi: xona bormi, chiqish kuni kirish kunidan
keyinmi, sanalar mavjud Confirmed bronlar bilan kesishadimi, tekshiriladigan
yana bron bormi. Birinchi uch tekshiruvdan birortasi o'tmasa, so'rov rad
etiladi (Unavailable). Kesishish tekshiruvi (R3) shu xonaning har bir
Confirmed broni uchun takrorlanadi va birinchi kesishishda to'xtaydi.

Faqat hamma tekshiruvdan o'tgan so'rov uchun yangi Booking yaratiladi,
ro'yxatga qo'shiladi va qabul qilinadi.

Xona yo'qligi va noto'g'ri sanalar tekshiruvi requirements.md da alohida
qoida sifatida yozilmagan, men dizaynni to'liq qilish uchun qo'shdim.


## Step 7 · Kod

Dastur hotel_booking.py faylida, Python da yozilgan. Klasslar class
diagrammasi bilan bir xil: Room, Booking, BookingService.

Kesishish tekshiruvi Booking.overlaps() ichida:
check_in < self.check_out and self.check_in < check_out. Qat'iy tengsizlik
chiqish kunini band qilmaydi.

BookingService._is_free() shu xonaning faqat Confirmed bronlarini
tekshiradi, shuning uchun bekor qilingan bron xonani yana bo'sh qiladi.

Natija R1–R5 ni isbotladi: R101 qabul qilindi, Omarning 13–15 so'rovi
Unavailable bo'ldi, bekor qilingandan keyin esa Omarning so'rovi qabul
qilindi (R102).

## Step 8 · Poyga: nima noto'g'ri ketdi

race_demo.py da Maya (R7, 12–14) va Omar (R7, 13–15) so'rovlarini ikkita
thread bilan bir vaqtda yubordim. Natija: ikkala bron ham Confirmed bo'ldi
(R101 va R102), ular 13-kechani bo'lishadi. Qoida "bitta xona, bitta kecha,
ko'pi bilan bitta mehmon" buzildi.

Sabab: book() da tekshirish (_is_free) va saqlash (append) alohida
qadamlar. Omar tekshirganda Maya hali saqlamagan edi, shuning uchun Omar
ham "bo'sh" javobini oldi. Bu poyga holati (race condition).

Eslatma: demo da tekshirish va saqlash orasiga sun'iy kechikish
(time.sleep(0.1)) qo'ydim, bo'shliqni ko'rinadigan qilish uchun. Xato
dizaynda mavjud, kechikish uni faqat ko'rsatdi.

Bir so'rovli test buni topmaydi, chunki xato faqat ikki so'rov bir vaqtda
kelganda chiqadi. Tuzatish keyingi mashg'ulotlarda (P09) qilinadi.
## P04 refactoring and SOLID

## Step 1 · Refactoring and behavior lock

Refactoring is a code structure change that preserves observable behavior.
Before changing structure, the P03 behaviors were covered by tests: search,
booking, overlap rejection, cancellation, view, date validation and the
same-room/same-night rule. The in-memory P03 race was reproduced and the
original result, "Double booking!", was retained while the module structure
changed. The P04 result was that the public behavior stayed the same even though
the implementation moved into classes and packages.

### What our code breaks

The original P03 design had one large `BookingService` that knew about rooms,
booking state, storage and notifications. This broke the separation of concerns:

- **Single Responsibility:** booking orchestration, storage and notification
  delivery were one responsibility graph.
- **Open/Closed:** adding a sender or store required changing existing service
  code.
- **Liskov Substitution:** no interfaces existed, so alternative implementations
  could not be substituted safely.
- **Interface Segregation:** clients would have been forced to depend on the
  whole service even if they needed one operation.
- **Dependency Inversion:** business logic depended on concrete implementation
  details rather than abstractions.

### Target design

The P04 package separates domain data and booking orchestration from storage and
notification interfaces:

- `reservations/domain.py`: `Room`, `Guest`, `DateRange`, `Reservation` and
  reservation status.
- `reservations/booking.py`: `BookingService` orchestration.
- `reservations/internal.py`: in-memory implementation.
- `rooms/catalog.py` and `rooms/internal.py`: room catalog contract and memory
  implementation.
- `notifications/internal.py`: email and SMS senders.
- `hotel_booking/notifications/broker.py`: notification contract infrastructure.

### Proof that behavior did not change

- The P04 unit suite contains 8 booking-domain tests and is green.
- R1–R5 remain demonstrated through search, acceptance, overlap rejection,
  cancellation and read-back behavior.
- R6 adds a failed-notification result without changing the accepted reservation
  or returning a failed booking.
- `SmsNotificationSender` implements the same notification contract as email.
  `BookingService` depends on `NotificationSender`, not an SMS or email class,
  so a sender can change without changing booking logic.

## P06 design notes
## Modules

| Modul | Ochiq shartnoma (boshqalar ishlatishi mumkin) | Ichki kod (faqat modul, main va testlar) |
|---|---|---|
| Rooms | Room, xonalar katalogi shartnomasi | InMemoryRoomCatalog |
| Reservations | BookingService, BookingResult, Reservation, DateRange, Guest, ReservationStatus, bronlar ombori shartnomasi | InMemoryReservationStore |
| Payments | PaymentStatus, to'lov xizmati shartnomasi | SimulatedPaymentService |
| Notifications | Confirmation, xabar yuboruvchi shartnomasi | EmailNotificationSender, SmsNotificationSender |

Python da har bir modul paket: ichki klasslar `internal.py` da turadi.

## Architecture rules

1. Reservations boshqa modullarning faqat ochiq shartnomasini ishlatadi
   (Rooms, Payments, Notifications ning ichki kodini emas). Shunda
   Notifications xabar yuborish usulini o'zgartirsa, bron kodiga tegilmaydi.
2. Rooms boshqa hech bir modulga bog'liq emas: u hamma narsa tayanadigan asos.
3. Payments va Notifications Reservations ga bog'liq emas. Strelkalar faqat
   Reservations dan tashqariga qarab ketadi, shuning uchun bog'liqlik aylanasi
   hosil bo'lmaydi.

Bu qoidalar pyproject.toml da import-linter shartnomalari sifatida yozilgan
va `lint-imports` buyrug'i bilan tekshiriladi.

Natija: 3 kept, 0 broken.

## Broken on purpose

Qoida 1 ("Reservations uses only the public contracts of other modules")
qizardi. Xabar hotel_booking.reservations.booking faylini va
hotel_booking.notifications.internal ni nomladi (booking.py ning import qatori,
l.8). Natija 2 kept, 1 broken edi. Qatorni olib tashlagandan keyin 3 kept,
0 broken.

## After

- Tests: `python -m unittest -v` → 8 ta test o'tdi; `lint-imports` → 3 kept, 0 broken.
- Demo: `python main.py --demo` → 9 qator chiqdi: `Free rooms 12-14 Nov: R7, R8` dan `Confirmation emails sent: 2` gacha.
- Race: `python main.py --race` → "Double booking!" chiqdi (poyga P09 da tuzatiladi).

`Before` bo'limi mavjud emas, shuning uchun oldingi xatti-harakat bilan
aynan bir xilligini qiyoslab tasdiqlash uchun baseline natija kerak.

# P07 design notes

## Capacity

P07 S1 dagi 200 qidiruv/minut o'rtacha 3.33 qidiruv/soniyaga teng. L04 qaydlari
topilmadi; `capacity.md` dagi kunlik bronlar, yozuv hajmi, saqlash muddati va
HTTP payload o'lchamlari taxmin sifatida belgilangan.

## Web API and PostgreSQL

Ilova Flask orqali `http://localhost:5080` da ishlaydi. `GET /rooms/availability`,
`POST /reservations` va `DELETE /reservations/{reservation_id}` amallari
`openapi.yaml` da hujjatlashtirilgan. PostgreSQL 18 R7 va R8 xonalarini
saqlaydi; PostgreSQL bron ombori mavjud `BookingService` bron qoidasini ishlatadi.

## Verification

- `python -m unittest -v`: 13 test o'tdi (8 ta avvalgi, 4 ta API, 1 ta ombor rad javobi testi).
- `lint-imports`: 3 kept, 0 broken.
- `curl.exe` javoblari: qidiruv 200, bron 201, ustma-ust bron 409, R8 broni 201,
  noto'g'ri sana 400, bekor qilish 204 va takroriy bekor qilish 404.
- Maya broni yaratilgach ilova qayta ishga tushirildi; xuddi shu sanalar uchun
  qidiruv R7 ni band deb ko'rsatdi. Bron qayta ishga tushgandan keyin ham DB da
  saqlangani tasdiqlandi; sinov bronlari keyin bekor qilindi.
- 3 raundda 8 tadan parallel API bron so'rovi yuborildi; har raundda bittasi
  201, qolgan yettitasi 409 oldi. PostgreSQL exclusion constraint va xona
  bo'yicha tranzaksion lock poyga holatida ham ustma-ust bronni rad etadi.
- `python main.py --demo` P06 ning 9 qatorini chiqardi; `python main.py --race`
  hanuz `Double booking!` ni ko'rsatadi. Bu demo xotiradagi P06 store poygasini
  ataylab namoyish etadi; veb API esa PostgreSQL cheklovi bilan himoyalangan.

P05/L03 ning to'liq rasmiy S1–S6 ro'yxati mavjud emas. Hozir S1–S3 tasdiqlangan
manbalardan qayd etildi; S4–S6 `quality-scenarios.md` da tasdiqlanmagan qoralama.

# P08 design notes

## Kesh qoidasi

Bron availability keshidan hech qachon o'qilmaydi. Bron qilish PostgreSQL'dagi
ma'lumotni tekshiradi, chunki qidiruv keshida eskirgan javob bo'lishi mumkin.

## Yakuniy natija

- Tekshiruv: 16 test + 3 import kontrakti = 19 yashil. Sahifadagi 14 + 3 = 17
  soni 12 ta P07 testi bo'lgan deb hisoblaydi; bu repoda esa P07 dan 13 test bor
  edi: `test_api.py` da 4 ta, `test_booking_service.py` da 9 ta. Qo'shimcha P07
  testi `test_store_rejection_returns_unavailable_without_sending_confirmation`;
  u qidiruv endpointi uchun emas. P08 da uchta test qo'shildi: stats hisoblagichlari,
  POST invalidatsiyasi va DELETE invalidatsiyasi. Sahifa oxirgi ikkitasini so'raydi.
- `--demo` va `--race` P06 dagi xatti-harakatni saqlab qoldi.
- O'lchov: keshsiz 1,000 qidiruv 2,000 DB tekshiruvini bajardi (o'rtacha
  76.794 ms, p95 107.596 ms). Kesh bilan 2 tekshiruv, 999 hit bo'ldi (o'rtacha
  18.376 ms, p95 32.016 ms).
- Invalidatsiyasiz sinovda Maya bron qilganidan keyin ham kesh R7 ni ko'rsatdi;
  Omarning bronini esa PostgreSQL 409 bilan rad etdi. Muvaffaqiyatli POST va
  DELETE endi `availability:version` ni oshiradi, keyingi qidiruv yangilanadi.

# P09 design notes

## Poyga va yechim

- Bir so'rovda ham, 5080 va 5081 dagi ikki Flask nusxasida ham exclusion
  constraint vaqtincha yo'q paytda ikkita parallel POST 201 qaytardi; PostgreSQL
  da bir xil sanalarga ikkita `Confirmed` bron paydo bo'ldi.
- `main.py --race` endi xotiradagi store lock'i sabab bir bronni qabul qilib,
  ikkinchisini rad etadi. Bu faqat bitta jarayon uchun; ko'p nusxali himoya
  `reservations_no_overlap` PostgreSQL constraint'idir.
- Constraint qo'shilgandan keyin to'g'ridan-to'g'ri takroriy INSERT rad etildi.
  Ikki nusxali race'da 201 va 409 qaytdi; faqat bitta tasdiqlangan bron qoldi.
- Guard-row sinovi: 500 ms ataylab ushlab turilgan lock uchun 510.34 ms kutish.
  Optimistic version sinovida yutqazgan tomon CAS'dan keyin overlap'ni qayta
  tekshirdi (jami 2 tekshiruv).

## Tekshiruv va hujjatlar

- `python -m unittest -v`: 18 test o'tdi. P09 uchun 2 test qo'shildi:
  save vaqtida aniqlangan overlap HTTP 409 bo'lishi, hamda parallel xotira
  bronlaridan faqat bittasi qabul qilinishi.
- `lint-imports`: 3 kept, 0 broken. Pylance o'zgartirilgan Python fayllarida
  xato yoki ogohlantirish ko'rsatmadi.
- Constraint'ni mavjud takroriy ma'lumot bilan yaratish rad etildi; R102
  `Cancelled` qilingach `reservations_no_overlap` yaratildi.
- Batafsil oqim: `docs/interleaving.md`; qaror: `docs/adr-003-booking-concurrency.md`.
- `docs/l05-notes.md` mavjud emas; tanlov sahifa tavsiyasi va o'z o'lchovlarim
  asosida qilindi.

# P10 design notes

## Concurrency yondashuvi

- **Actor model:** navbatdan xabar oladigan worker actorga o'xshaydi, lekin
  bitta jarayonli ilovaga to'liq actor runtime kerak emas.
- **Reactive streams:** hodisalarni operatorlar va subscriberlar orqali
  o'tkazishga mos; bitta tasdiq xabarini topshirish uchun stream abstraksiyasi
  ortiqcha.
- **Fork-join:** parallel kichik ishlardan natija kerak bo'lganda foydali.
  Email yuborish bron javobini kutdirishi yoki unga natija qaytarishi shart emas.
- **Structured concurrency:** vazifa umrini boshqarish va bekor qilish
  muhim. Bu yechim standart worker threadlardan foydalanadi va `main.py` dagi
  `finally` orqali qabul qilingan ishlarni drain qiladi.
- **Software transactional memory:** PostgreSQL yozuvi va emailni atomik
  qilolmaydi. Bronlarning ishonchli manbai PostgreSQL bo'lib qoladi.

Men bounded queue'ni tanladim: u tez qaytadi, xotiradagi navbatni cheklaydi va
qaysi email ishi rad etilganini hisoblaydi. Standart sig'im 10, workerlar soni
1. 30 ta request'li burst 1.7 soniyada qaytdi; 18 email ishi rad etildi.
Capacity `10000` shu burstni qabul qildi, ammo worker yuborib bo'lguncha navbat
o'sishini yashirdi. Cheklovlari: navbat xotirada, process crash'da tugallanmagan
xabarlar yo'qolishi mumkin; `reserve()` esa DB transaction commit'dan oldin
xabarni queue'ga topshiradi. Bardoshli yechim P17 transactional outbox.
O'lchovlar `docs/queue-trace.md` da, qaror `docs/adr-004-notification-concurrency.md` da.

## Tekshiruv va o'lchovlar

- Sinxron email bilan 30 ta ketma-ket bron 32.3 soniya oldi; eng sekin
  so'rov 1.12 soniya bo'ldi.
- Queue bilan bitta bron 201 qaytardi va 90.299 ms oldi; email request
  qaytgandan keyin tugadi.
- Capacity `10000` bilan 30 bron 1.7 soniyada qaytdi. Keyin
  `accepted=30`, `completed=30`, `queued=0` bo'ldi.
- Capacity `10` bilan ham 30 bron 1.7 soniyada qaytdi. 18 notification rad
  etildi, 12 qabul qilindi; 12 soniyadan keyin hammasi yakunlandi.
- Graceful server shutdown qabul qilingan ishlarni drain qildi; qolgan
  yo'qotish chegarasi queue trace'da qayd etildi.
- `python -m unittest -v`: 21 test o'tdi; `lint-imports`: 3 kept, 0 broken.
- `python main.py --race`: `Only one guest has R7.`

# P11 design notes

- Red test: bir xil `Idempotency-Key` bilan ikkita bir xil POST yuborilganda,
  ikkalasi ham 201 va aynan bir xil javob tanasini qaytarishi, omborda esa
  bitta bron qolishi kerak. Hozirgi API kalitni hisobga olmaydi; ikkinchi POST
  409 qaytaradi, chunki xona birinchi so'rovda band bo'lgan.
- Flask va psycopg arxitekturasiga moslashtirildi: `RequestServices` bron
  servisi va idempotency omborini bir request-scoped unit of work orqali beradi.
  PostgreSQL kalit INSERT'i savepoint ichida bajariladi; kalit va bron bir
  connection/transaction'da yoziladi. READ COMMITTED takror INSERT'dan keyingi
  SELECT yangi commit qilingan kalitni ko'rishini ta'minlaydi; P09 exclusion
  constraint'i ustma-ust bronlar uchun yakuniy himoya bo'lib qoladi.
- Bir xil kalit/body oldingi reservation ID bilan aynan bir xil 201 JSON
  javobini qaytaradi; boshqa body 422, bron rad etilsa kalit bo'shatiladi.
  Sarlavhasiz so'rov P10 dagi kabi ishlaydi. `with_backoff` timeout/connection
  xatolarida jitter va deadline bilan qayta urinadi; doimiy xatolar qayta
  urinilmaydi.
- Sinovlar: avvalgi 21 ga P11 uchun 6 ta API/retry testi qo'shildi; jami 27
  test o'tdi. `lint-imports`: 3 kept, 0 broken. `py_compile` muvaffaqiyatli.
- PostgreSQL/HTTP tekshiruvi: takror POST bir xil 201 va body qaytardi; boshqa
  body 422, kalitsiz ustma-ust bron 409 qaytardi. Parallel bir xil-key
  so'rovlari ham bitta reservation ID oldi. Sinovdan keyin faqat shu ikki
  vaqtinchalik reservation/key jufti o'chirildi; avval mavjud bo'lgan bron
  bazada qoldi.
- `idempotency_keys` dagi yozuvlar avtomatik eskirmaydi va cleanup job mavjud emas;
  ADR-005 bu cheklovni ochiq qayd etadi.

# P12 design notes

- Yangilash 404 berdi, chunki bron primaryda commit bo'lgan, lekin sahifani replika
  berdi va u o'zgarishni hali qo'llamagan edi. Replika lagicha o'quv so'rovini
  uzaytiradigan pauza bu 404 holatini yaqqol ko'rsatdi.
- `hotel-wrote-at` cookie yozuvdan keyin 5 soniya o'z o'qishlarini primaryga
  yo'naltirdi. Replika orqada turganda cookie yozgan mijoz 200 oldi, cookie yo'q
  mijoz esa 404 oldi.
- Uch live yangilash tekshiruvida replay pauza qilinganda: cookie bilan
  `R102` 200 va `Hotel-Read-From: primary` oldi; cookie siz shu bronni 404 va
  `Hotel-Read-From: replica` oldi; 6 soniyadan keyin cookie ham 404 va replica
  oldi.

# P12c design notes

- Agar karta kompaniyam bizniki bo'lsa, depozit va saga holatini
  `payments` o'rniga hotel bazasiga qaytarardim, chunki reyting va charge
  yozuvlari bir transaction ichida bo'lib recovery atomiklashadi. Lekin payment
  uzilishlari va fraud audit uchun payments chegarasini saqlash ishonchliroq.
