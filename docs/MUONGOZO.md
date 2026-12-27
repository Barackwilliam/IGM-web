# Muongozo wa ujenzi: IGM Global Commerce Platform

Huu ndio mpangilio wa kazi. Kanuni za kila siku ziko kwenye `CLAUDE.md`.

## 1. Tunaanza na nini

**Backend na website kwanza, kisha Android, iOS mwisho.**

| Mpangilio | Kwa nini |
|---|---|
| 1. Backend (Django) | Sheria zote za bei, stock, order na malipo zinakaa hapa. Web na app zinatumia backend hiyo hiyo. |
| 2. Website | Wauzaji na staff wa IGM wanafanya kazi hapa. Bila wao hakuna bidhaa za kuonyesha kwenye app. Kurekebisha web pia ni haraka kuliko kutoa toleo jipya la app. |
| 3. Android (Flutter) | Inaanza baada ya mzunguko wa order na malipo kufanya kazi kwenye web, ili app isijengwe juu ya API inayobadilika. |
| 4. iOS | Nje ya toleo la kwanza. Itatumia sehemu kubwa ya code ya Flutter; itahitaji Mac na akaunti ya Apple Developer. |

App ya kwanza ni ya **mteja** tu. Wauzaji na staff watatumia website, ambayo itafanya kazi vizuri kwenye simu.

## 2. Ratiba

Wiki zinahesabiwa kuanzia siku ya kuanza iliyokubaliwa na mteja.

| Wiki | Kazi | Kinachoonyeshwa kwa mteja |
|---|---|---|
| 1 | Requirements. Sambamba: msingi wa Django, login na roles | Requirements kwa idhini |
| 2 | Database design, user flows, design system, screens | Screens kwa idhini **kabla ya kujenga kurasa** |
| 3 | Wauzaji, maduka, bidhaa, picha, stock, idhini ya admin | Muuzaji anafungua duka na bidhaa inaidhinishwa |
| 4 | Catalogue, search, cart, checkout, orders | Mteja anaweka order kwenye staging |
| 5 | Malipo, hesabu za wauzaji, delivery, notifications | Order inalipwa (sandbox) hadi kufikishwa |
| 6 | Refunds, disputes, malalamiko, ripoti, payouts. API ya app; app inaanza | Admin anasimamia mzunguko wote |
| 7 | App ya Android: catalogue, cart, malipo, tracking | App kwenye simu halisi |
| 8 | Testing kamili, usalama, kurejesha backup, marekebisho | Ripoti ya majaribio |
| +siku 30 | Production, Google Play, bugs, training, handover | Mfumo ukiwa live |

Wiki ya 6 na 7 ndizo zenye hatari kubwa ya kuchelewa. Tukibanwa, tunapunguza mapambo na ripoti za ziada, kamwe sio usalama wa malipo au majaribio.

## 3. Mambo ya nje ya kuanza wiki ya 1

Haya yanategemea watu wengine na yanaweza kuchelewesha kazi hata code ikiwa tayari. Akaunti zote ziwe kwa jina la IGM Horizon Limited.

- **Payment gateway:** kuomba akaunti na sandbox. Wa kulinganisha: Selcom, AzamPay, ClickPesa. Vigezo: mitandao yote, kadi, refund, payout, gharama, nyaraka wanazotaka.
- **Google Play:** akaunti ya *organization*. Inahitaji D-U-N-S number, ambayo inaweza kuchukua wiki kadhaa. Akaunti binafsi mpya inalazimika kufanya closed test ya watu 12 kwa siku 14 mfululizo.
- **SMS:** provider na sender ID.
- **Domain, Render na Supabase.**

## 4. Muundo wa mfumo

```
backend/            Django
  accounts/         users, roles, MFA, addresses
  sellers/          maombi, uthibitisho, maduka
  catalog/          categories, bidhaa, picha, stock
  orders/           cart, checkout, orders, historia ya status
  payments/         gateway adapters, malipo, refunds, payouts
  ledger/           daftari la pesa
  delivery/         usafirishaji, proof of delivery
  support/          malalamiko, returns, disputes
  notifications/    SMS na email adapters
  reports/          ripoti
  audit/            nani alibadilisha nini na lini
  api/              REST API (v1) ya app
mobile/             Flutter
docs/               nyaraka
```

Sheria za biashara zinaandikwa mara moja kwenye `services.py` ya kila app. Web na API zote zinaziita hizo; hazirudii hesabu.

**Kanuni zisizovunjwa:**

- Order moja inaweza kuwa na bidhaa za wauzaji wengi. Inagawanywa kwa kila muuzaji, na kila sehemu ina status yake.
- Status inabadilika kwa hatua zinazoruhusiwa tu, na kila badiliko linaandikwa kwenye historia.
- Fedha ni `Decimal`, kamwe sio `float`. Kila shilingi inaandikwa kwenye ledger; mistari ya ledger haifutwi.
- Order inakuwa "imelipwa" baada ya backend kuthibitisha na gateway, sio kwa ujumbe wa browser au app.
- Webhook ikirudiwa haibadilishi kitu mara ya pili. Checkout ikibonyezwa mara mbili inatoa order moja.
- Stock inapunguzwa ndani ya transaction yenye lock, ili bidhaa ya mwisho isiuzwe mara mbili.
- Kila query ya muuzaji inachujwa kwa duka lake, na kuna test inayothibitisha hilo.

**Supabase na Render:**

- Supabase inatumika kama Postgres na storage ya picha. Data API yake izimwe, kwa sababu inaweza kufungua tables bila kupitia ruhusa za Django.
- Proof of delivery na nyaraka za wauzaji zinakaa kwenye bucket ya private.
- Staging na production zina database tofauti. Production inahitaji plan yenye backups na isiyolala.

## 5. Kiwango cha ubora

**Muonekano**
- Design system moja: rangi za logo, font moja, spacing na components zinazorudiwa.
- Bluu ndiyo rangi kuu. Njano ni ya kusisitiza tu, na maandishi juu yake yawe meusi.
- Screens zinaanza na upana wa 360px, kisha tablet na desktop.
- Kila screen ina hali nne: inapakia, tupu, kosa, na yenye data.
- Bei zinaandikwa `TSh 25,000`. Ujumbe wa kosa unasema tatizo na cha kufanya.

**Kasi**
- Picha zinabanwa na kupunguzwa ukubwa; listi zina pagination.
- Lengo: kila ukurasa uonekane ndani ya sekunde 0.5 kwenye 4G ya kawaida, picha ya kwanza ikiwemo.
- Server ijibu ndani ya 100 ms hata database ikiwa na bidhaa nyingi; idadi ya queries isikue na idadi ya bidhaa (kuna test).
- Render na Supabase ziwe region moja, na Render isiwe plan inayolala.

**Usalama**
- MFA kwa staff, rate limiting kwenye login na OTP, HTTPS pekee, secrets kwenye environment variables.
- Dependencies zinakaguliwa kwa vulnerabilities na leseni.

**Kazi imekamilika pale tu ambapo:**
1. Inafanya kazi mwanzo hadi mwisho kwenye staging, kwenye simu na desktop.
2. Ina tests, pamoja na za ruhusa na makosa, na CI imepita.
3. Vitendo muhimu vinaandikwa kwenye audit log.
4. `CLAUDE.md` imesasishwa.
5. Mteja ameiona kwenye demo na kuikubali (kwa hatua kubwa).

## 6. Jinsi tunavyofanya kazi

1. Tunachukua kipengele kimoja. Claude anaeleza mpango kwa ufupi; William anakubali au anarekebisha.
2. Claude anajenga, anaandika tests, anahakiki na kuonyesha screenshots.
3. William anajaribu na kutoa maoni. Kisha PR kwenda `main`.
4. Kila wiki: demo ya staging na ripoti fupi kwa mteja (kilichokamilika, kinachofuata, vikwazo, maamuzi yanayohitajika).

Mteja akiomba kitu kipya, kinaandikwa na kukubaliwa pamoja na gharama na muda kabla ya kujengwa.

## 7. Maamuzi yanayohitajika

| Swali | Pendekezo | Mwamuzi | Mwisho |
|---|---|---|---|
| Lugha | Kiswahili kwanza, na Kiingereza kwa kubadilisha | IGM | Wiki 1 |
| Commission ya IGM | Asilimia moja, inayoweza kubadilishwa kwa category | IGM | Wiki 1 |
| Gharama ya delivery | Bei maalum kwa mkoa/eneo | IGM | Wiki 1 |
| Cash on delivery | Isiwepo toleo la kwanza | IGM | Wiki 1 |
| Muuzaji analipwa lini | IGM wameamua: mteja akithibitisha kupokea. Asipothibitisha: akumbushwe siku 3, kisha staff waamue | IGM | Wiki 2 |
| Pesa zinashikiliwa wapi | Kwa provider au benki yenye leseni, sio akaunti ya kawaida ya IGM | IGM + mwanasheria | Wiki 2 |
| Return: siku ngapi na nani analipia | IGM iandike sera | IGM | Wiki 2 |
| Payment gateway na SMS | Baada ya kulinganisha gharama | IGM + William | Wiki 2 |

## 8. Toleo la kwanza liko tayari lini

Pale mtu halisi anapoweza, bila msaada wetu: kupata bidhaa, kuiweka kwenye order na kuilipia; muuzaji kuipokea na kuituma; delivery kufuatiliwa; staff wa IGM kuona kila hatua; malipo na deni la muuzaji kukaguliwa; na tatizo kuripotiwa na kushughulikiwa.
