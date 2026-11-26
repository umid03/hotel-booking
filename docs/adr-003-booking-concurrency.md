# ADR-003: Parallel bronlarda overlap'ni PostgreSQL'da taqiqlash

Holati: Qabul qilingan, 26 noyabr 2026

## Muammo

Ikki alohida `REPEATABLE READ` so'rovi bir vaqtda R7 ni bo'sh deb o'qib, so'ng
ikkalasi ham tasdiqlangan bron yozishi mumkin. Buni bitta Python jarayonidagi
lock to'xtatmaydi: veb ilova bir nechta nusxada ishlashi yoki boshqa yozuvchi
to'g'ridan-to'g'ri PostgreSQL'ga murojaat qilishi mumkin.

## Qaror

PostgreSQL `reservations_no_overlap` exclusion constraint'i har bir xona uchun
kesishuvchi, `Confirmed` bronlarni taqiqlaydi. Taqqoslashda
`daterange(check_in, check_out, '[)')` ishlatiladi: chiqish kuni bo'sh qoladi.
`btree_gist` extension `room_number WITH =` shartini ta'minlaydi.

Ilova tez va tushunarli javob uchun `has_overlap` tekshiruvini saqlaydi, ammo
parallel yozuvlarda yakuniy qaror constraint'ga tegishli. Psycopg'dagi
`ExclusionViolation` `OverlapRejected` ga aylantiriladi; servis buni
`Unavailable`, API esa 409 qilib qaytaradi. INSERT alohida savepoint'da
bajariladi, shuning uchun constraint xatosi tashqi request tranzaksiyasini
bekor holatga keltirmaydi.

Har HTTP so'rovi o'z PostgreSQL ulanishi va tranzaksiyasidan foydalanadi.
Xotiradagi ombor ham tekshiruv va qo'shishni bitta lock ostida bajaradi, lekin
bu faqat `--race` demosini himoyalaydi; DB constraint o'rnini bosa olmaydi.

## Ko'rib chiqilgan variantlar

- **Faqat ilova tekshiruvi:** alohida jarayonlar bir xil eski holatni ko'rishi
  mumkin; poyga sinovida ikki 201 qaytdi.
- **Guard-row `FOR UPDATE`:** boshqa tranzaksiyani qator bo'yicha kutdiradi.
  Sinovda taxminan 500 ms ushlab turilgan lock uchun 510.34 ms kutish kuzatildi;
  qo'shimcha guard jadvali va issiq qator talab qiladi.
- **Optimistic version:** compare-and-swap yutqazgan bron overlap tekshiruvini
  qayta bajarishi kerak. Sinovda yutqazgan so'rov ikki overlap tekshiruvi qildi.

## Oqibatlar

- Bir nechta ilova nusxasi va bevosita SQL INSERT ham bir xil qoidaga bo'ysunadi.
- To'qnashuvli eski ma'lumot constraint yaratilishiga yo'l qo'ymaydi; avval
  ularni bekor qilish yoki to'g'rilash kerak. P09 sinovida DDL aynan shu sabab
  bilan birinchi urinishda yiqildi.
- Qidiruv keshi bron qoidasi uchun manba emas; PostgreSQL constraint'i
  `availability:version` keshidan mustaqil ishlaydi.
