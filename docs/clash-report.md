# Clash report

| Editor | Timestamp relation | Result |
| --- | --- | --- |
| Maya tablet | base version {} | late checkout wins first at A:1 |
| Maya web | stale basedOn {} | VersionStale |
| Front desk | 200 ms older tablet clock, basedOn B:1 | extra bed lost; late checkout stays |

The timestamp is not trusted; the stored version vector determines
compare-and-advance decisions. Extra-bed conflict is retained in `clashes`.
