# Kesh tajribasi: bo'sh xonalarni qidirish

Bronlar uchun ishonchli ma'lumot PostgreSQL'da saqlanadi. Redis faqat qidiruv
javobining nusxasini 30 soniyaga saqlaydi.

## O'lchovlar

Har bir yugurishda 12–14 noyabr sanalari uchun 1,000 ta ketma-ket qidiruv
yuborildi. Bu kompyuterdagi vaqtlar; boshqa qurilmada farq qilishi mumkin.

| Holat | Qidiruvlar | DB tekshiruvlari | Keshdan javob | O'rtacha | p95 |
|---|---:|---:|---:|---:|---:|
| Keshsiz | 1,000 | 2,000 | 0 | 76.794 ms | 107.596 ms |
| Cache-aside, TTL 30 s | 1,000 | 2 | 999 | 18.376 ms | 32.016 ms |

Ikki xonali va bitta foydalanuvchili bu ketma-ket sinovda ikkala p95 ham S1 dagi
1 soniyadan past bo'ldi. Bu 200 qidiruv/daqiqa yuklamasini isbotlamaydi. Kesh
2,000 ta DB tekshiruvini 2 taga tushirdi. 40 xona bo'lsa, shu hisob
40,000 dan 40 taga tushadi: 39,960 ta tekshiruvga kam.

## Eskirgan javob (invalidatsiyadan oldingi sinov)

1. Redis bo'sh paytda 12–14 noyabrni qidirdim: HTTP 200, R7 va R8 chiqdi; javob keshga yozildi.
2. Maya shu sanalarda R7 ni band qildi: HTTP 201, bron raqami `R101`.
3. 30 soniya o'tmasdan yana qidirdim: HTTP 200, ammo R7 hanuz ro'yxatda edi.
   Bu javob eskirgan, chunki bron PostgreSQL'da saqlangan edi.
4. Omar ustma-ust sanalarga R7 ni band qilmoqchi bo'ldi: HTTP 409. Bron qoidasi
   keshga emas, PostgreSQL'ga murojaat qiladi.

## Invalidatsiyadan keyin

Bron muvaffaqiyatli saqlangach `availability:version` oshadi. Keyingi qidiruv
yangi kalitdan foydalanib, PostgreSQL'dan yangilangan javob oladi: Maya bronidan
keyin faqat R8 chiqadi. Muvaffaqiyatli bekor qilish ham versiyani oshiradi va
bo'shatilgan xona keyingi qidiruvda ko'rinadi.

## Qaynoq kalit va keyingi tor joy

Yangi yil sanalari uchun 1,000 qidiruvda 999 ta kesh hit'i va 1 ta miss bo'ldi.
Ko'pchilik bir xil sanalarni qidirsa, bitta kalit ko'p so'rovga javob beradi.
Bron yoki bekor qilish versiyani o'zgartiradi: oldingi nusxalar darhol
ishlatilmaydi, lekin TTL tugaguncha Redis'da qolishi mumkin.

Qidiruvlarning ko'pi endi Redis'dan javob oladi. Bron esa tekshirish va saqlashni
PostgreSQL'da bajarishi kerak; keyingi tekshiriladigan tor joy shu yozish yo'li.
Bir vaqtda kelgan ikkita kesh miss'i PostgreSQL'ga alohida murojaat qilishi mumkin.

Bu tajribada elektr energiyasi o'lchanmadi. DB tekshiruvlari kamaygani ish hajmi
kamayishini ko'rsatadi, lekin S6 dagi 20% energiya kamayishini isbotlamaydi.
