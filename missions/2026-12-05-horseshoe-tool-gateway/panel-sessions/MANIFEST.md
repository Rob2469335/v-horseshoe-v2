# Panel Session Export Manifest

Directory: `missions/2026-12-05-horseshoe-tool-gateway/panel-sessions/`
All files are `opencode session export <id>` output, UTF-8, captured 2026-12-05.
The SHA-256 is of the exported file, not of the model's internal state.

## Refutation round (claims supplied)

| File | Session | Bytes | SHA-256 |
|---|---|---|---|
| `glm.json` | `ses_db8321b60ffeGLiV48AhoqR7RS` | 161285 | `1DA7B52F2F5AA98FA66F98CEDDEC8E0788D5808CE2BB7EBD272AD9F660CF6828` |
| `minimax.json` | `ses_db8321b5dffes3vOYgroBL2eVl` | 293245 | `8127B55195185096CB51B305FAA929DA0E8B6A79306AA3A300DE4CBBFA336DE2` |
| `qwen.json` | `ses_db8321b57ffejMaSfHKb2ybQS9` | 292148 | `688D9132BF1275B16F479E0DE663D0CA0A1A6E67B034E95F0B08E6681A4710FD` |
| `mimo.json` | `ses_db8321b5bffeBuKT3eQLjLPppv` | 250707 | `933A11FEDCC448ECC74233BD40BD20D418FB117D5011BC9DEC29683874D82BFA` |

## Full-read round

| File | Session | Bytes | SHA-256 |
|---|---|---|---|
| `fullread-glm.json` | `ses_db8495c3effeA9sXe4tqcqqFL6` | 184917 | `878328853D21E7968C4D959DB06BCF7D97A5BD2123ADF5F728C6F18C5EC8A359` |
| `fullread-minimax.json` | `ses_db84cdda6ffeg4w1cbKEHsBq4w` | 217892 | `40F10FE73D440240764A008C210791D07815D98D2F12C5A2ED7C7F04B40CBA1F` |
| `fullread-mimo.json` | `ses_db84cdda2ffe3NPycXmfsB29de` | 188292 | `BAD40CE5E2A81661504DC5A9929CB15C7381C479D277C171A6CB066F6F3B89C4` |
| `fullread-qwen.json` | `ses_db84cdd9fffebQrmdYSIb3GI6H` | 189694 | `3B92E4151E6290C1567DAC501E919D52643362EE7415B771F2D0D4458EE02A90` |

## First reviewer round

| File | Session | Bytes | SHA-256 |
|---|---|---|---|
| `reviewer-correctness-1.json` | `ses_db84dfbe1ffe8FOQpKfeCgiOOA` | 709195 | `C0387DCFC8B2FBA1574ACA50BE66D33A98F48EF514850895525909A38934177F` |
| `reviewer-security-1.json` | `ses_db84dfbe1ffd5M3pFxlRFdFBDd` | 782837 | `F1CE6D9188DAF1A15167E48A7754E5191D3F66A066037CB6B5595763C2EC4E44` |

## Post-repair reviews and researcher record

| File | Session | Bytes | SHA-256 |
|---|---|---|---|
| `reviewer-correctness-2.json` | `ses_db82feeeeffeDH8XO7o3HT8hfB` | 726008 | `262471DF53D4F58AD7C4C314AD4A8815B092A77679514B32D11BA7804443C4FF` |
| `reviewer-security-2.json` | `ses_db82feeedffeAPpDEs0q8pPetY` | 869666 | `95F748257263372DED26F09CA14FA0868FC992CBAD52BEBBD63733A388D043F5` |
| `researcher-f1f2f4.json` | `ses_db820aa2effe3Pj5ZEJyuv5ZGv` | 705444 | `742A393EA92893E02ACA358962FC3C12735ACB46CF46D2CD0501E59D7659A666` |

## Blind SOTA round

| File | Session | Bytes | SHA-256 |
|---|---|---|---|
| `blind-glm.json` | `ses_db82b1af7ffeB1hhoN9n8ItMoZ` | 222877 | `08122186AFC03E0DDFCF82D1CB681017E3BF0F210176C1417AFEF25077F4BEB8` |
| `blind-minimax.json` | `ses_db82b1af3ffeLoiy03pRClLQ3n` | 362876 | `C088829F282F48C964112452446D96176DDB282867BDB98B2AA71CDE20D7B2D6` |
| `blind-mimo.json` | `ses_db82b1aedffegu0lEgyCqvQ17n` | 347977 | `9AACD5F1F5E4639EF1439D962D2D0D4992868EAF893E04B84FB1F7A373E6F02D` |
| `blind-qwen.json` | `ses_db82b1ae5ffeD6E2WAGBZXkUdD` | 309162 | `652B84561FA613AF7A5A9258799C66D2711E6BD3F29EDD9F00371C96B4E52816` |

## Calibration round

| File | Session | Bytes | SHA-256 |
|---|---|---|---|
| `calibration-glm.json` | `ses_db8210a5dffeKauZuG9KSoP52Q` | 121670 | `305B7BC4FE0ED499B1C29BFDF09CB3935B4D0C3DB9276F5381AE9F51328E2682` |
| `calibration-minimax.json` | `ses_db8210a57ffe6DuQCnblnjqu4S` | 156165 | `27BF43ACC674CFD76C19E6016A15398CEF2175920399A3F631049344AF6B332F` |
| `calibration-mimo.json` | `ses_db8210a50ffeDVRcbiJfRBpgXs` | 114571 | `02EEA5B7DD1EE58FDCC036BC0955D4A406A2EE6F2D91B1F6D848B93425CC3A8A` |
| `calibration-qwen.json` | `ses_db8210a3cffe0BWvaqHK0jMboT` | 124082 | `AE6581682C7A988E0588E022EC6EC9A339D8FF2F4DF031543E3066114017AF16` |

## Notes

- The session exports contain model messages, tool calls, and file snippets the models
  read. They do not contain the token file; the token was never opened by these sessions.
- Session exports are evidence of what the session recorded, not an independent proof of
  the served model route; served-route verification requires the provider-side record.
- `researcher-f1f2f4.json` is the post-hoc researcher record; it explicitly notes the
  tree changed during the observation window.
