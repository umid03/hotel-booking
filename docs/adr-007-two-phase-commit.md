# ADR-007: bron va depozit uchun ikki fazali commit

- Status: Superseded by ADR-008
- Date: 2026-12-05
- Extends: ADR-003 (bron qoidasi bazada), ADR-005 (xavfsiz qayta urinish)

## Context

Bron hotel_booking bazasida, depozit esa payments bazasida saqlanadi.
Manual R901 tajribasida hotel bronni commit qildi, depozit tranzaksiyasi esa
commit qilinmasdan qoldi; R901 kompensatsiya bilan o'chirildi.

## Decision

Bron va depozit `PREPARE TRANSACTION` orqali ikkala bazada tayyorlanadi.
Commit qarori hotel bazasidagi `decisions` jadvaliga o'z tranzaksiyasida yozilib
commit qilinadi. Qarordan keyin ikkala tayyor tranzaksiyani
`COMMIT PREPARED` bilan yakunlaymiz. Muvaffaqiyatsiz yoki depozit olinmagan
jarayonda ikkala tayyor tranzaksiyani `ROLLBACK PREPARED` bilan bekor qilamiz.

## Consequences

Average/median measurements in this environment: ordinary 86.315 ms median,
2PC 246.051 ms median. 2PC around 2.85 times slower. It performs 2 PREPARE,
a durable decision, and 2 COMMIT PREPARED operations instead of ordinary
transactions. Locks may remain while waiting for the decision.

Preparing then crashing leaves prepared transactions and their locks until an
operator resolves them; automatic recovery is not implemented.

If deposit is declined, no hotel or payment commit occurs. Payment service
unavailability produces 503. Email notifications are queued before commit
because P10's queue behavior remains; commit does not undo an accepted email
job.
