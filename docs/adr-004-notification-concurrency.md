# ADR-004: Tasdiqlash xabarlarini bounded queue orqali yuborish

Holati: Qabul qilingan, 2026-11-26

## Muammo

Sinxron email yuborish bron so'rovini pochta serverini kutishga majbur qiladi.
Bir soniyalik kechikish bilan 30 ta ketma-ket bron 32.3 soniya oldi; eng sekin
so'rov 1.12 soniya bo'ldi. Tasdiqlash xabarini yuborish bron javobidan keyin
ham bajarilishi mumkin.

## Qaror

`BookingService` ishlatayotgan `NotificationSender` shartnomasi o'zgarmaydi.
`QueuedNotificationSender` xabarni cheklangan `queue.Queue` ga `put_nowait`
qiladi; background workerlar xabarlarni mustaqil yuboradi. Standart sig'im 10,
workerlar soni 1. Navbat to'la yoki yopilgan bo'lsa, xabar `rejected`
hisoblagichiga yoziladi, bron esa muvaffaqiyatli qoladi.

`GET /stats` accepted, rejected, completed va navbatda turgan xabarlarni
ko'rsatadi. `queued` yuborilayotgan xabarlarni hisoblamaydi. Graceful server
shutdown `close(drain=True)` chaqirib, qabul qilingan ishlar tugashini kutadi.

## Rad etilgan variantlar

- **Sinxron yuborish:** sodda, lekin o'lchovda har bir so'rov taxminan bir
  soniyalik pochta kechikishini kutdi.
- **Cheklanmagan navbat:** tez qaytaradi, ammo ortiqcha yukda xotira va
  yetkazish kechikishi cheksiz o'sishi mumkin.
- **Har bron uchun alohida thread:** ishni request'dan chiqaradi, ammo parallel
  yuborishlar va resurslarga chegara qo'ymaydi.
- **To'liq actor framework:** bitta turdagi xabarni bitta jarayonda qayta
  ishlash uchun oddiy worker queue yetarli; framework ortiqcha murakkablik.
- **Fork-join:** parallel kichik ishlardan natija yig'ish uchun mos; bron
  javobiga email yuborish natijasi kerak emas.

## Oqibatlar

- Capacity `10000` bilan 30 bron 1.7 soniyada qaytdi va 30 xabar qabul qilindi.
  Capacity `10` bilan ham 30 bron 201 qaytardi, lekin 18 xabar rad etildi;
  12 qabul qilinib keyin yakunlandi. Queue bron javobini tezlashtiradi, email
  throughput'ini emas.
- Navbat to'lsa, ayrim mehmonlar xona bron qiladi, lekin tasdiq emailini
  olmaydi. Queue rad javobi PostgreSQL bronini bekor qilmaydi.
- Navbat jarayon xotirasida. Jarayon kutilmaganda to'xtasa, qabul qilingan
  tugallanmagan xabarlar jimgina yo'qolishi mumkin; qayta urinish uchun durable
  yozuv yo'q.
- `BookingService.reserve()` `store.save()`dan keyin tasdiqni navbatga qo'yadi,
  lekin request-scoped unit of work commit bo'lishidan oldin. Worker tez
  ishlasa, transaction keyin xato bo'lgan taqdirda ham commit bo'lmagan bron
  uchun email yuborishi mumkin.
- Graceful shutdown qabul qilingan xabarlarni drain qiladi; bu jarayon
  qulashidan himoya qilmaydi. P17 transactional outbox bardoshli yechim bo'ladi.

## Qachon qayta ko'rib chiqish kerak

Haqiqiy email yuborish yoki bir nechta ilova nusxasi ishga tushirilganda,
shuningdek jarayon xatosidan keyin emailni tiklash talabi paydo bo'lganda,
qarorni transactional outbox va qayta urinadigan worker foydasiga qayta ko'rib
chiqish kerak.
