# ADR-005: Bronni xavfsiz qayta yuborish

- Status: accepted
- Date: 2026-12-02
- Extends: ADR-003 (bron qoidasi bazada), ADR-004 (email navbati)

## Context

Mijoz bron so'rovini yuborib, javobni olmasligi mumkin. Bron commit bo'lgan,
faqat HTTP javobi yo'qolgan holatda mijoz qayta yuborsa, P09 exclusion
constraint'i o'zining avvalgi bronini 409 bilan rad etadi. Mijozga aslida
muvaffaqiyatli bo'lgan amal muvaffaqiyatsizdek ko'rinadi.

## Decision

`POST /reservations` ixtiyoriy `Idempotency-Key` sarlavhasini qabul qiladi.
Mijoz bitta bron niyati uchun kalit yaratib, shu niyatni qayta yuborganda
o'zgartirmay ishlatadi. Sarlavha berilmasa, P10 dagi xatti-harakat saqlanadi.

Reservations modulida `IdempotencyStore` shartnomasi, xotira ombori va
PostgreSQL ombori bor. PostgreSQL ombori bron ombori bilan **bitta connection
va bitta transaction** ishlatadi. Kalitning PRIMARY KEY cheklovi parallel
takrorlarni ketma-ketlashtiradi. Dublikat INSERT savepoint ichida bajariladi:
faqat SQLSTATE `23505` dublikat deb qaraladi, qolgan xatolar ko'tariladi.
Request transaction `READ COMMITTED` ishlatadi, shunda unique conflict'ni
keltirib chiqargan transaction tugagach, keyingi SELECT saqlangan qatorni
ko'ra oladi. P09 exclusion constraint'i parallel ikki xil kalit bilan ham
ustma-ust bronni to'xtatishda yakuniy himoya bo'lib qoladi.

So'rov hashi guest name, email, room number, check-in va check-out maydonlaridan
shu tartibda tuzilgan compact JSON array ustida MD5 bilan hisoblanadi; hash
faqat so'rovlarni solishtiradi, autentifikatsiya yoki xavfsizlik uchun
ishlatilmaydi.
Bir xil kalit va bir xil hash avvalgi reservation ID bilan 201 qaytaradi; bir
kalit boshqa hash bilan qayta ishlatilsa, `application/problem+json` va 422
`IdempotencyKeyReused` qaytadi. Bron rad etilsa kalit o'sha transaction ichida
o'chiriladi. Kutilmagan xato transaction'ni rollback qiladi.

Takror javobi avvalgi response baytlarini saqlab qayta o'ynamaydi; u reservation
ID dan qayta tuziladi. Hozirgi API'da takrorning `notification_failed` qiymati
`false` bo'ladi. Mijoz qayta urinishini tezlashtirish uchun
`hotel_booking/api_retry.py` exponential backoff, full jitter va umumiy
deadline yordamchisini beradi. Standart holda faqat timeout va connection
xatolari qayta uriniladi; boshqa vaqtinchalik xatolar, masalan HTTP 503,
chaqiruvchi bergan `retryable` predikati bilan aniq tanlanadi.

## Consequences

- Javobi yo'qolgan, lekin commit bo'lgan bronni ayni kalit bilan qayta so'rash
  ikkinchi bron yaratmaydi va reservation ID ni qaytaradi.
- Bir xil kalitga o'zgargan body yuborish 422 bo'ladi; boshqa kalitlar alohida
  bron niyatlari hisoblanadi.
- Kalit saqlash va bron bitta transaction'da: commit bo'lsa ikkalasi ham
  saqlanadi, rollback bo'lsa ikkalasi ham bekor bo'ladi.
- Kalitlar hozircha avtomatik tozalanmaydi. Ular `idempotency_keys` jadvalida
  muddatsiz saqlanadi; cleanup job P11 doirasida yozilmagan.
- Transaction'dagi `READ COMMITTED` P09 dagi tarixiy `REPEATABLE READ`
  tajribasidan farq qiladi. Bronlar to'g'riligining kafolati baribir
  `reservations_no_overlap` constraint'idir.

## Rejected

- O'xshash bronlarni qidirish aniq niyatni aniqlamaydi; mehmon haqli ravishda
  bir xil xona va sanalarni alohida bron qilishni xohlashi mumkin.
- Kalitni mijozda tekshirish server jarayoni yoki ma'lumotlar bazasi
  qulagandagi holatni hal qilmaydi.
