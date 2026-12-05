# Replika qanchalik ortda ishlaydi

Mening kompyuterimda o'lchandi: PostgreSQL 18 Docker da, replika xuddi shu mashinada.

| Lahza | replay_lag | bytes_behind |
| --- | --- | --- |
| Hech narsa bo'lmayotganda | 4.721 ms | 0 |
| 200 000 qator qo'shilgandan darhol keyin | 308.253 ms (eski) | 21057752 |
| Bir soniyadan keyin | 57.437 ms | 144 |

Yana ikki burstdan keyin, bir soniyadan so'ng replay_lag: 25.825 ms va 213.433 ms.

Burstdan darhol keyin replay_lag oxirgi tinch o'lchovni ko'rsatdi: u replika tasdiqlagan
oxirgi o'zgarishning kechikishi, hozir qo'llanayotgan o'zgarishniki emas. Aynan shu lahzada
ishonchli raqam bytes_behind.

Demak, katta yozuvdan keyin taxminan 308.433 ms ichida replikaga yuborilgan o'qish
uni o'tkazib yuborishi mumkin, bitta bronda esa bir-ikki millisekund ichida ham.

## Replika to'xtatilganda

- Oddiy asinxron holatda replika to'xtatilganda o'qishlar primarydan javob berdi.
- Sinxron `remote_apply` rejimida replika to'xtatilganda `Ali` broni javob bermay
  10 soniya kutdi (`000 in 10.011258 s`), shu paytda primaryda count 0 bo'ldi va
  waiting event `SyncRep` edi. Replika qaytgach Ali count 1 bo'ldi. Shuning uchun
  P12 asinxron replikatsiyani saqlaydi.
