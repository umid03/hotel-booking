# Quality scenarios

## Manfaatdor tomonlar
- Mehmon: tez, ishonchli bron; xona ikki marta sotilmasin.
- Qabulxonachi: bo'sh xonalarni tez ko'rish, hamma bir xil javob oladi.
- Menejer/ega: daromad yo'qolmasin; narx va to'lov qoidalarini o'zgartira olish.
- Buxgalter: to'lovlar va depozit aniq hisoblanadi.
- Dasturchi: kod oson o'zgaradi va sinaladi.

## Ssenariylar

Hozircha kurs manbalaridan faqat S1–S3 tasdiqlandi. S4–S6 quyida avvalgi
qoralamadan qoldi va rasmiy ro'yxat emas.

| # | Sifat | Ssenariy | O'lchov | Holat |
|---|---|---|---|---|
| S1 | Yuklama | 200 mehmon bir daqiqa ichida qidiradi | 200 qidiruv/60 soniya; o'rtacha 3.33 qidiruv/soniya | P07 da tasdiqlangan |
| S2 | To'g'rilik | Ikki mehmon bir xonani bir vaqtda band qilmoqchi | Bir xil kechalar uchun ikkilangan tasdiqlangan bron bo'lmasligi kerak | API'da PostgreSQL exclusion constraint bilan himoyalangan; P06 xotira demo-si poygani ko'rsatadi |
| S3 | Ishonchlilik | Xabar yuborish xato bersa ham bron saqlanadi | Xabar xatosi bronni bekor qilmasligi kerak | P06 ADR namunasida tasdiqlangan |
| S4 | O'zgartirish osonligi | Oldindan to'lov 30% dan 40% ga o'zgaradi | Faqat Payments qoidasi o'zgaradi; Reservations kodida 0 qator o'zgaradi | Qoralama, tasdiqlanmagan |
| S5 | Tezlik | Qabulxonachi 30 kechalik oraliqda bo'sh xonalarni qidiradi | 50 ta xona bo'lganda javob 1 soniyadan kam (95% so'rovda) | Qoralama, tasdiqlanmagan |
| S6 | Boshqarish | Menejer R8 ni kelasi haftaga ta'mirga chiqaradi | O'sha kechalarga R8 uchun 0 ta yangi bron qabul qilinadi | Qoralama, tasdiqlanmagan |