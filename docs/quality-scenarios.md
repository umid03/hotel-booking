# Quality scenarios

## Manfaatdor tomonlar
- Mehmon: tez, ishonchli bron; xona ikki marta sotilmasin.
- Qabulxonachi: bo'sh xonalarni tez ko'rish, hamma bir xil javob oladi.
- Menejer/ega: daromad yo'qolmasin; narx va to'lov qoidalarini o'zgartira olish.
- Buxgalter: to'lovlar va depozit aniq hisoblanadi.
- Dasturchi: kod oson o'zgaradi va sinaladi.

## O'lchanadigan ssenariylar

S1–S3 loyiha talablari va mavjud hujjatlarga tayangan. P05 uchun to'liq oltita
ssenariy bo'lishi maqsadida S4–S6 loyiha taklifi sifatida yozildi. L03 taqdimoti
berilmagani sababli bu uch mezon kursning rasmiy qiymatlari deb da'vo qilinmaydi.

| # | Sifat | Manba / qo'zg'atuvchi | Javob va o'lchov | Holat |
|---|---|---|---|---|
| S1 | Yuklama | 200 mehmon bir daqiqada xonalarni qidiradi. | p95 javob vaqti 1 soniyadan oshmaydi; 200 qidiruvning barchasi 60 soniya ichida qayta ishlanadi. | Kurs talabi. Lokal P08 o'lchovi 107.596 ms p95 cache-siz va 32.016 ms cache bilan; bu bitta foydalanuvchili ketma-ket o'lchov, 200 qidiruv/minut yuk sinovi emas. |
| S2 | To'g'rilik | Ikki mehmon bir vaqtda bir xona va bir xil kechalarni band qilmoqchi. | Bir xil xona/sana uchun aynan bittasi 201, ikkinchisi 409 oladi; bazada faqat bitta Confirmed bron bo'ladi. | Kurs talabi. PostgreSQL exclusion constraint, parallel API test va P09 poyga tekshiruvi mavjud. |
| S3 | Ishonchlilik | Bron saqlangach tasdiq xabari yuborilmay qoladi. | Bron Accepted/Confirmed saqlanadi; javob xabar xatosini bildiradi, lekin bronni bekor qilmaydi. | Kurs talabi. R6, failed sender testi va notification queue kodi mavjud. |
| S4 | O'zgartirish osonligi | Menejer depozit qoidasini 30% dan 40% ga o'zgartiradi. | Hisoblangan depozit bron summasining 40% bo'ladi; Reservations modulida biznes xatti-harakat o'zgarmaydi. | Kurs sahifasiga to'g'ridan-to'g'ri P05 qiymatlari qo'yilmadi; bu loyiha talabi sifatida saqlanadi. |
| S5 | Tezlik | Qabulxonachi 50 xona va 30 kechalik oraliqda qidiradi. | 200 qidiruv/minut yukida javoblarning kamida 95%i 1 soniyadan tez keladi. | Kurs sahifasidan ma'lum umumiy texnik mezon; boshqa sonli qiymatlar kursda rasmiy tasdiqlanmagan. |
| S6 | Boshqarish | Menejer R8 ni tanlangan kelgusi sanalarda ta'mirga yopadi. | R8 shu sanalarda availability javobida chiqmaydi va yangi Confirmed bron qabul qilinmaydi. | Kurs sahifasidan ma'lum umumiy mezon; hozirgi kodda out-of-service funksiyasi yo'q. |

### O'lchash bo'yicha izoh

S1 va S5 alohida yuklama sinovlari bilan o'lchanadi: ketma-ket bitta foydalanuvchi
sinovi bir daqiqalik parallel yukni isbotlamaydi. S2 ni ishlab chiqarish
saqlash yo'lida tekshirish uchun PostgreSQL bilan integratsion test kerak.
S4 va S6 funksiyalari mavjud bo'lmagani uchun hozircha qabul mezoni sifatida
belgilangan, joriy xatti-harakat sifatida emas.