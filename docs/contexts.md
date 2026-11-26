# Contexts

## Words

| So'z | Manba | Ma'nosi |
|---|---|---|
| Room | R1–R5, kod | Mehmonxona xonasi, masalan R7 (standard), R8 (deluxe) |
| Room type | R1 misoli | Xona turi: standard yoki deluxe |
| Guest | R2, kod | Bron qiladigan odam (Maya, Omar) |
| Stay | P05 sahifasi, kod (DateRange) | Mehmon qaysi kechalarda turishi: kirish va chiqish sanalari |
| Check-in / check-out | R2, kod | Kirish kuni (band) va chiqish kuni (band emas) |
| Night | R3 | Bir kecha. Qoida: bir xona, bir kecha, ko'pi bilan bir mehmon |
| Free / available | R1 | Berilgan kechalarda xonada faol bron yo'q |
| Search | R1 | Bo'sh xonalarni qidirish (find free rooms) |
| Reservation (booking) | R2–R5, kod | Mehmonning xonaga qilgan broni, id bilan (R101) |
| Reservation id | R2, R5 | Bronning noyob raqami: R101, R102 |
| Overlap (clash) | R3, kod | Ikki bron kamida bir kechada kesishadi |
| Accepted | R2, R6, kod | Bron qabul qilindi |
| Unavailable | R3, kod | So'ralgan kechalarda xona band, bron rad etildi |
| InvalidDates | kod (BookingResult) | Sanalar noto'g'ri (chiqish kuni kirishdan oldin) |
| Confirmed | R5 | Bronning holati: faol bron |
| Cancelled | R4, R5 | Bronning holati: bekor qilingan, xona yana bo'sh |
| Cancel | R4, kod | Bronni bekor qilish |
| Confirmation (message) | R6, kod | Mehmonga yuboriladigan tasdiq xabari |
| Notification sender | kod (NotificationSender) | Xabar yuboruvchi (email, SMS) |
| Notification failed | R6, kod | Xabar yuborilmadi, lekin bron saqlangan |
| Sent | P05 sahifasi | Xabar yuborilgan holati |
| Store | kod (ReservationStore) | Bronlar saqlanadigan joy |
| Deposit | P05 sahifasi | Oldindan to'lov (masalan 30%), kodda hali yo'q |
| Paid | P05 sahifasi | To'lov holati, kodda hali yo'q |
| Price / rate | P05 sahifasi | Xona narxi, deluxe qimmatroq, kodda hali yo'q |
| Out of service | P05 sahifasi | Xona ta'mirda (R8 kelasi hafta), kodda hali yo'q |



## Rooms
**Vazifasi:** mehmonxonada qanday xonalar borligini, ularning turi va narxini, va xona hozir ishlatilishi mumkinligini biladi.
**So'zlari:** Room, Room type, Price / rate, Out of service.
**Nimaga javob beradi:** "R7 qanday xona?", "Deluxe bir kechasi qancha turadi?", "R8 kelasi hafta ishlaydimi?"
**Nimani bilmaydi:** kim qachon band qilgani.

## Reservations
**Vazifasi:** mehmonlarning bronlarini qabul qiladi, saqlaydi va bekor qiladi; bir xona, bir kecha, ko'pi bilan bir mehmon qoidasini himoya qiladi.
**So'zlari:** Reservation (booking), Reservation id, Guest, Stay, Check-in / check-out, Night, Overlap, Search, Accepted, Unavailable, InvalidDates, Confirmed, Cancelled, Cancel, Store.
**Nimaga javob beradi:** "R7 12–14 noyabrda bo'shmi?", "R101 broni nima holatda?"
**Nimani bilmaydi:** xona qancha turishini, mehmon to'laganini, xabar qanday yuborilishini.

## Payments
**Vazifasi:** bron uchun qancha to'lanishini hisoblaydi va to'lov holatini kuzatadi (oldindan to'lov, to'langan yoki yo'q).
**So'zlari:** Deposit, Paid.
**Nimaga javob beradi:** "Bu bron uchun oldindan to'lov qancha?", "R101 to'langanmi?"
**Nimani bilmaydi:** xona bo'shligini, bron sanalarini tekshirishni.
**Eslatma:** kodda hali yo'q, mehmonxonaning istagi (30% oldindan to'lov).

## Notifications
**Vazifasi:** mehmonga tasdiq xabarini yuboradi (email, SMS) va xabar yuborilgan yoki yo'qligini bildiradi.
**So'zlari:** Confirmation (message), Notification sender, Sent, Notification failed.
**Nimaga javob beradi:** "R101 uchun tasdiq yuborildimi?"
**Nimani bilmaydi:** bron qabul qilinadimi yoki yo'qmi, bu Reservations qarori. Xabar yuborilmasa ham bron saqlanadi (R6).


## Same word, different meaning

### Room
| Kontekst | Room nimani anglatadi |
|---|---|
| Rooms | Haqiqiy xona: turi (standard/deluxe), narxi va ishlayotgan yoki ta'mirdaligi |
| Reservations | Bron bog'langan va kechalar bo'yicha band qilinadigan narsa; bu yerda faqat xona raqami (R7) kerak |
| Payments | Narxi to'lov hisoblanadigan mahsulot |
| Notifications | Xabar matnidagi so'z ("Sizning xonangiz R7") |

### Cancel
| Kontekst | Cancel nimani anglatadi |
|---|---|
| Reservations | Bron holati Cancelled bo'ladi va kechalar yana bo'sh (R4) |
| Payments | Oldindan to'lov bilan nima qilinishi masalasi (qaytarish yoki yo'q); qoida hali belgilanmagan |
| Notifications | Mehmonga bekor qilish haqida xabar yuborish |
| Rooms | Hech narsa: xonaga bekor qilish tegishli emas |

### Confirmed / Paid / Sent
Uchta holat, uch xil kontekst, uch xil egasi:
| So'z | Kontekst | Ma'nosi |
|---|---|---|
| Confirmed | Reservations | Bron faol, xona shu kechalarga band |
| Paid | Payments | Oldindan to'lov olingan |
| Sent | Notifications | Tasdiq xabari yuborilgan |

Bu uchtasi bir-biriga bog'liq emas: bron Confirmed bo'lib, Sent bo'lmasligi mumkin
(aynan R6: xabar yuborilmadi, bron saqlangan). Confirmed bo'lib, hali Paid
bo'lmasligi ham mumkin.

### Free (bo'sh)
| Kontekst | Free nimani anglatadi |
|---|---|
| Rooms | Xona ta'mirda emas, ishlatish mumkin |
| Reservations | So'ralgan kechalarda faol bron kesishmaydi |

Mehmonga "xona bo'sh" deyish uchun ikkala shart ham bajarilishi kerak.
## Rule owners

Har bir qoidaga bitta ega tayinlandi. Ega: shu qoidani o'zgartirish kerak bo'lsa, faqat shu kontekstning kodi o'zgaradi.

| # | Qoida | Ega | Sabab |
|---|---|---|---|
| 1 | Bir xona, bir kecha, ko'pi bilan bir mehmon (R3) | Reservations | Kim qachon band qilganini faqat Reservations biladi |
| 2 | Chiqish kuni kirish kunidan keyin bo'lishi kerak (InvalidDates) | Reservations | Bu bron sanalarining qoidasi |
| 3 | Bekor qilingan bron kechalarni yana bo'sh qiladi (R4) | Reservations | Bron holati va band kechalar shu yerda |
| 4 | Xabar yuborilmasa ham bron saqlangan va Accepted qoladi (R6) | Reservations | Bronni saqlash va qabul qilish qarori shu yerda; Notifications bronni bekor qila olmaydi |
| 5 | Faqat ishlayotgan xonalar taklif qilinadi (R8 ta'mirda) | Rooms | Xona ishlayotganini faqat Rooms biladi |
| 6 | Deluxe xonaning bir kechasi qimmatroq | Rooms | Narx xona turining xususiyati |
| 7 | Bron qilganda 30% oldindan to'lov olinadi | Payments | To'lov summasi va holati Payments ning ishi |
| 8 | Mehmon tasdiq xabarini oladi | Notifications | Yuborish usuli (email, SMS) shu yerda |
## Between contexts

### 1. Reservations → Rooms (savol)
- **Savol:** IsRoomInService(roomId, stay): "Bu xona shu kechalarda ishlayaptimi?"
- **Beriladi:** roomId, checkIn, checkOut
- **Javob:** inService (true yoki false)
- **Nega:** bron qabul qilishdan oldin ta'mirdagi xona (R8) taklif qilinmasligi kerak (5-qoida).

### 2. Payments → Rooms (savol)
- **Savol:** GetNightlyRate(roomId): "Bu xonaning bir kechasi qancha turadi?"
- **Beriladi:** roomId
- **Javob:** ratePerNight
- **Nega:** oldindan to'lovni (30%) hisoblash uchun narx kerak (6 va 7-qoidalar).

### 3. Reservations ⇢ Payments va Notifications (hodisa)
- **Hodisa:** ReservationAccepted ("bron qabul qilindi")
- **Maydonlari:** reservationId, guest, roomId, checkIn, checkOut
- **Payments undan oladi:** reservationId, roomId, checkIn, checkOut (qancha kecha va qaysi xona, oldindan to'lov hisoblanadi)
- **Notifications undan oladi:** reservationId, guest, roomId, checkIn, checkOut (tasdiq xabari matni uchun)

### 4. Reservations ⇢ Payments va Notifications (hodisa)
- **Hodisa:** ReservationCancelled ("bron bekor qilindi")
- **Maydonlari:** reservationId, guest, roomId, checkIn, checkOut
- **Payments undan oladi:** reservationId (oldindan to'lov bilan nima qilinishini hal qilish uchun; qoida hali belgilanmagan)
- **Notifications undan oladi:** reservationId, guest (bekor qilish xabari uchun)

### Qoidalar
- Hodisa nomi o'tgan zamonda ("bo'ldi"): u faktni e'lon qiladi, qabul qiluvchi uni o'zgartira olmaydi.
- Qabul qiluvchi xato bersa, hodisa bekor bo'lmaydi: Notifications xabar yubora olmasa, ReservationAccepted baribir kuchda (R6).
- Kontekstlar bir-birining ichki obyektlarini ko'rmaydi: faqat yuqoridagi maydonlar o'tadi.