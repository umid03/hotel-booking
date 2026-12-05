# ADR-006: biroz eskirgan bo'lishi mumkin bo'lgan o'qishlar replikaga beriladi

- Status: accepted
- Date: 2026-12-05
- Extends: ADR-002 (kesh), ADR-003 (bron qoidasi bazada), ADR-005 (xavfsiz qayta urinish)

## Context

Mehmonxona ilovasi o'qish va yozuvlarni bitta PostgreSQLga yuboradi. O'qishlar
yozuvlardan ko'p. Ikkinchi PostgreSQL o'qishlarni olishi mumkin, lekin u WAL
o'zgarishlarini bir lahza keyin qo'llaydi. Mening o'lchovlarimda replikada tinch
holatda 4.721 ms lag, 200 000 qatordan keyin 308.433 ms gacha replay lag kuzatildi.

## Decision

Yozuvlar primaryda bajariladi. Qidiruvning keshga tushmagan yo'li va
`GET /reservations/{id}` replikaga boradi.

Bron yoki bekor qilish muvaffaqiyatli bo'lgach `hotel-wrote-at` cookie belgilanadi.
Cookie 5 soniya davomida shu mijozning o'qishlarini primaryga yo'naltiradi. Boshqa
mijozlar va cookie muddati tugagan mijozlar replikani ishlatadi.

Replika toxtagan yoki ulana olmagan bo'lsa, o'qish primaryda qayta bajariladi.
Replika toxtatilganda kuzatilgan primary fallback taxminan 2 soniya o‘tgan:
ulanishni tiklashga urinishning o‘zida kechikish bo‘ldi.
Har bir javob `Hotel-Read-From: primary|replica` bilan belgilanadi.

Primary bronni tasdiqlashdan oldin replika remote_apply bilan kutmaydi.

## Consequences

O'z yozuvini qilgan mijoz 5 soniya ichida bronini yoki bekor qilishini ko'radi.
Boshqa mijozlar replikadan bir lahza eskirgan ma'lumot olishi mumkin.

Eskirgan qidiruv 30 soniyalik Redis keshiga yozilishi mumkin. PostgreSQL
exclusion constraint ikkita tasdiqlangan bronni baribir oldini oladi.

Replika toxtaganda o'qish primaryga o'tadi, bronlar esa primaryda davom etadi.
Primary yo'qolganda replikaga hali yetib bormagan bronlar yo'qolishi mumkin.

## Rejected

Hamma o'qish primaryda: replikadan foydalanish yo'qotiladi.

Synchronous remote_apply: replikani kutish bronlarni replikaga bog'laydi;
replika toxtaganda yozuvlar tasdiqlanmay qolishi mumkin.
