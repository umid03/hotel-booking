# P09 · Bron poygasining ketma-ketligi

## PostgreSQL'dagi takrorlash

Poyga oynasi faqat sinov uchun `HOTEL_SLOW_STEP=1` bilan ochildi. Har bir HTTP
so'rovi o'z PostgreSQL ulanishi va `REPEATABLE READ` tranzaksiyasida ishladi.
`tools/race_http.py` bir xil R7 va 12–14 noyabr sanalariga ikkita POST yubordi.

Exclusion constraint vaqtincha olib tashlanganida, bitta API nusxasiga yuborilgan
ikkala so'rov ham 201 qaytardi. DB'da R101 va R102 — ikkita `Confirmed` bron
qoldi. Xuddi shu sinov 5080 va 5081 portlaridagi ikkita API nusxasi bilan ham
takrorlandi; u yerda ham ikkala javob 201 bo'ldi. ID qaysi mehmonga berilishi
so'rovlar ketma-ketligiga bog'liq emas: PostgreSQL sequence ikkalasiga ham
alohida ID berdi.

Interleaving:

1. Maya va Omar alohida tranzaksiyalarda `has_overlap` tekshiruvini bajaradi;
   ikkalasi ham R7 bo'sh degan natija oladi.
2. Sinovdagi bir soniyalik pauza paytida hech biri yozmaydi.
3. Ikkala so'rov `reservation_id_seq` dan alohida qiymat oladi.
4. Har biri o'z qatorini qo'shib commit qiladi. Exclusion constraint bo'lmagani
   uchun ikkinchi INSERT birinchi qatordan to'xtamaydi.

`REPEATABLE READ` tranzaksiya boshidagi snapshot'ni saqlaydi. U parallel
tranzaksiyalarning mavjud bo'lmagan bronni tekshirganini o'zi bilan o'zi
muvofiqlashtirmaydi. Shu sababli faqat avvalgi `has_overlap` tekshiruviga
ishonish yetarli emas.

## To'rtta tuzatishni solishtirish

| Tuzatish | Poyga natijasi |
|---|---|
| In-process lock | With one instance, yes. With two, no. |
| Guard-row `FOR UPDATE` | Umumiy qo'riqchi qatorida ikkinchi tranzaksiya kutadi; sinov `READ COMMITTED` da o'tkazildi. |
| Optimistic version | Umumiy version qatoridagi CAS yutqazgan tomonni qayta tekshirishga majbur qiladi. |
| PostgreSQL exclusion constraint | Barcha instance va yozuvchilar uchun kesishuvchi bronni DB rad etadi. |

**Savol:** qoida bir nechta jarayon uchun qayerda yashashi kerak?
**Javob:** PostgreSQL'da, chunki hamma instance va boshqa yozuvchilar bitta
exclusion constraint'ga bo'ysunadi.

## Guard-row sinovi

Toza holatda R7 uchun `room_booking_guard` qatori yaratildi. Birinchi
`READ COMMITTED` tranzaksiya `SELECT ... FOR UPDATE` bilan qatorni ushlab turdi;
ikkinchisi shu qatorni kutdi. Birinchi tranzaksiya bronni yozib commit
qilganidan keyin ikkinchisi davom etdi va birta mavjud bronni ko'rdi.
O'lchangan kutish **510.34 ms** bo'ldi (birinchi tranzaksiya sinovda 500 ms
ushlab turildi). Bu bitta sinov o'lchovi, umumiy unumdorlik va'dasi emas.

## Optimistic-version sinovi

Ikkala tranzaksiya ham `version=0` va nol ta overlap ko'rdi. Omar versionni
0 dan 1 ga oshirib R102 ni yozdi. Maya `WHERE version=0` compare-and-swap
qadamida yutqazdi, tranzaksiyani tugatdi va overlap tekshiruvini qaytadan
o'tkazdi. Qayta tekshiruv `version=1` va bitta bronni ko'rdi. Maya jami ikki
marta overlap tekshiruvini bajardi: birinchi urinish natijasi bekor bo'ldi,
ikkinchi urinish yangilangan holatni tekshirdi.

## Yakuniy himoya

Takroriy ma'lumot bilan `reservations_no_overlap` constraint'ini qo'shish
urinishida PostgreSQL DDL'ni rad etdi: R7 va `[2026-11-12, 2026-11-14)`
oraliqlari to'qnashdi. R102 `Cancelled` qilinib, constraint qayta qo'shilgach
muvaffaqiyatli yaratildi. Keyingi to'g'ridan-to'g'ri, takroriy INSERT ham
`reservations_no_overlap` xatosi bilan rad etildi.

Ikki API nusxasidagi yakuniy parallel sinovda bitta POST 201, ikkinchisi 409
qaytardi va DB'da faqat bitta `Confirmed` bron qoldi. PostgreSQL xatosi
`OverlapRejected` ga, undan servisdagi `Unavailable` natijasiga va HTTP 409 ga
aylantirildi. Har ikki serverning `databaseQueries` hisoblagichi 2 ga yetdi:
ikkala so'rov ham overlap tekshiruvi va ID ajratish bosqichidan o'tib, yutqazgan
INSERT constraint'da to'xtaganini tasdiqlaydi. `main.py --race` esa xotiradagi
do'kon uchun lock qo'shilgandan keyin bitta `Accepted`, bitta `Unavailable`
ko'rsatdi; bu lock faqat bitta jarayon doirasida ishlaydi.

## O'qituvchi savollariga qisqa javoblar

- **Anomaliya:** write skew (predicate anomaly). Ikkala tranzaksiya bir xil
  bo'sh to'plamni o'qib, alohida yangi qator qo'shdi; bu lost update emas.
- **Repeatable Read:** o'qilgan mavjud qatorlarni snapshot ichida barqaror
  ko'radi, lekin bo'sh predicate bo'yicha boshqa tranzaksiya bilan yozuvni
  serializatsiya qilmaydi.
- **Bron qatoridagi `FOR UPDATE`:** overlap bo'lmasa qulflanadigan bron qatori
  yo'q. Guard-row alohida, oldindan mavjud qator bo'lishi kerak.
- **Ilova lock'i:** faqat bitta jarayon oqimlarini sinxronlaydi; boshqa instance
  o'z lock'iga ega va birinchisini ko'rmaydi.
- **Pessimistic va optimistic:** guard-row yutqazganni kutkazdi (510.34 ms);
  version CAS sinovida yutqazgan tomon qayta tekshirdi (jami 2 overlap query).
- **Constraint va `btree_gist`:** constraint barcha SQL yozuvchilarini qamraydi;
  extension GiST exclusion indeksida xona uchun `=` va sana oralig'i uchun
  `&&` operatorlarini birga ishlatish imkonini beradi.
- **Pre-check:** odatiy to'qnashuvni saqlashga urinishdan oldin aniqlab,
  tushunarli 409 beradi; DB constraint esa yakuniy haqiqatni saqlaydi.
- **Savepoint:** rad etilgan INSERT'dan keyin tashqi request tranzaksiyasini
  ishlatishda davom ettirishga imkon beradi.
- **Sequence:** `nextval` parallel so'rovlarga noyob ID beradi. Qatorlarni sanab
  ID yasashda ikkalasi ham R101 olishi va bron qoidasi emas, primary key xatosi
  yuz berishi mumkin.
