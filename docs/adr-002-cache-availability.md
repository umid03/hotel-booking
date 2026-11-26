# ADR-002: Bo'sh xona qidiruvini Redis'da keshlash

Holati: Qabul qilingan, 25 noyabr 2026

## Muammo

Ikki xona uchun 1,000 ta keshsiz qidiruv 2,000 ta mavjudlik tekshiruvini bajardi.
Xonalar soni 40 bo'lsa, xuddi shu ish 40,000 ta tekshiruv bo'lardi. Kesh bilan
o'tkazilgan o'lchovda 2 ta tekshiruv bajarildi, qolgan 999 so'rov Redis'dan javob
oldi. Sinov bitta foydalanuvchi va ikki xona bilan o'tgani sababli, u
200 qidiruv/daqiqa talabini tasdiqlamaydi.

Qidiruv natijasi bron yoki bekor qilishdan keyin o'zgaradi. Invalidatsiyasiz
sinovda Maya R7 ni band qilganidan keyin ham qidiruv R7 ni bo'sh deb ko'rsatdi.
Shunga qaramay, Omar shu sanalarga R7 ni band qilmoqchi bo'lganda PostgreSQL'dagi
bron qoidasi so'rovni rad etdi.

## Qaror

Faqat `GET /rooms/availability` natijasi cache-aside usulida keshlanadi:
avval Redis'dan izlanadi, kalit bo'lmasa PostgreSQL'dan olinib Redis'ga yoziladi.
Kalitda sanalar va `availability:version` qiymati bor; TTL 30 soniya.
Muvaffaqiyatli bron yoki bekor qilish versiyani oshiradi, shuning uchun keyingi
qidiruv eski kalitni topmaydi. Eskirgan kalit TTL tugaganda o'chadi.

PostgreSQL bronlarning ishonchli manbai bo'lib qoladi. Bron yaratish ham,
bekor qilish ham keshdagi qidiruv natijasiga tayanmaydi.

## Ko'rib chiqilgan boshqa yo'llar

- **Keshsiz:** sodda, lekin har qidiruv xonalar sonicha DB tekshiruvi bajaradi.
- **Faqat TTL:** kod kamroq bo'ladi, ammo bron qilingan xona 30 soniyagacha
  qidiruvda bo'sh ko'rinib turishi mumkin.
- **Faqat invalidatsiya:** bron ortidan natija yangilanadi, lekin TTL bo'lmasa
  eski kalitlar muddatsiz yig'ilib qolishi mumkin.

## Oqibatlar

- O'lchovda 1,000 qidiruv uchun DB tekshiruvlari 2,000 dan 2 taga tushdi.
  40 xona uchun nazariy hisob 40,000 dan 40 taga tushadi.
- Invalidatsiya o'tkazib yuborilsa, eskirgan nusxa ko'pi bilan qolgan 30 soniya
  davomida ishlatilishi mumkin. Bron baribir PostgreSQL'da tekshiriladi.
- Har bir muvaffaqiyatli bron va bekor qilish umumiy versiyani oshiradi; bronlar
  ko'paygan paytda kesh nusxalari tez-tez yaroqsiz bo'ladi.
- Redis ishlamasa qidiruv va invalidatsiya xatosi ko'rinadi; PostgreSQL'ga jim
  fallback yo'q. Bron DB'ga saqlangandan keyin Redis invalidatsiyasi yiqilsa,
  mijoz xato olsa ham bron DB'da qolishi mumkin.
- Bir vaqtda kelgan ikkita cache miss bitta so'rovga birlashtirilmaydi; ikkalasi
  ham PostgreSQL'dan tekshirishi mumkin.

## Qachon qayta ko'rib chiqish kerak

P09 da bron yozish qidiruvdan muhimroq tor joyga aylansa yoki haqiqiy yuklamada
kesh hit ulushi bu sinovdagidan ancha past bo'lsa, qarorni qayta ko'rib chiqish.
