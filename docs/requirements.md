# Requirements: Hotel booking app, version 1

Bronlar ikki joydan keladi (veb-sayt va qabulxona) va bitta umumiy ro'yxatga
tushadi. Kunlar oralig'ida kirish kuni band hisoblanadi, chiqish kuni esa
band hisoblanmaydi. Masalan, 12–14 noyabr = 12 va 13-kecha.

## R1 · Bo'sh xonalarni qidirish
Ilova berilgan sana oralig'ida bo'sh bo'lgan barcha xonalarni ko'rsatadi.
- Misol: 12–14 noyabrda qaysi xonalar bo'sh? → R7, R8
- Proof: Bron yo'q bo'lganda qidiruv R7 va R8 ni qaytaradi.

## R2 · Xonani band qilish
Mehmon ismi, xona va sana berilsa, xona bo'sh bo'lganda ilova bronni qabul
qiladi va unga yangi id beradi.
- Misol: Maya R7 ni 12–14 noyabrga band qiladi → Accepted, id R101
- Proof: Bron qabul qilingandan keyin qidiruv R7 ni 12–14 uchun qaytarmaydi.

## R3 · To'qnashuvni rad etish
Bitta xona, bitta kecha, ko'pi bilan bitta mehmon. Sanalari kamida bir kechada
kesishadigan ikkinchi bron rad etiladi.
- Misol: Omar R7 ni 13–15 noyabrga so'raydi (13-kecha band) → Unavailable
- Proof: R101 mavjud bo'lganda R7 uchun 13–15 so'rovi Unavailable qaytaradi,
  R7 uchun 14–16 so'rovi esa qabul qilinadi.

## R4 · Bronni bekor qilish
Bekor qilingan bron o'sha kechalardagi xonani yana bo'sh qiladi.
- Misol: Maya R101 ni bekor qiladi → R7 12–14 uchun yana bo'sh
- Proof: Bekor qilingandan keyin Omarning 13–15 so'rovi qabul qilinadi.

## R5 · Bronni ko'rish
Qabulxona bron id bo'yicha uning ma'lumotlarini ko'ra oladi: mehmon, xona,
sanalar va holat.
- Misol: R101 → Maya, R7, 12–14 noyabr, Confirmed
- Proof: Bekor qilingandan keyin R101 holati Cancelled bo'ladi.

## R6 · Failed message (xabar yuborilmasa)
Agar tasdiq xabarini yuborib bo'lmasa, bron saqlangan va Accepted bo'lib qoladi,
xato esa xabar qilinadi.
(If the confirmation cannot be sent, the booking stays saved and Accepted,
and the failure is reported.)
- Misol: Maya R7 ni 12–14 noyabrga band qiladi, pochta serveri ishlamayapti →
  Accepted R101, notification_failed = true
- Proof: Xabar yuborilmaganda ham saqlangan bronlar soni 1 ga teng
  (test_a_failed_confirmation_keeps_the_booking).