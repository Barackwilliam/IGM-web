# CLAUDE.md — IGM Global Commerce Platform

## 🔒 SHERIA ZA KUDUMU (Claude: soma na fuata hizi kila session)

### A. Mwanzo wa session
- Soma faili hili lote kabla ya kufanya kitu chochote.
- Kama sehemu zilizo chini bado zina [placeholders]: project hii haijaandikiwa bado. Chunguza code (folders, package.json/requirements, config files), jaza kila sehemu, commit na push, kisha nieleze kwa ufupi ulichojaza.
- Kama faili tayari limejazwa: nieleze kwa mistari 3-5 hali ilivyo sasa na hatua inayofuata, kisha niulize tuanze na nini. Usianze kazi kabla sijajibu.
- Usisome files nyingi bila sababu. Soma tu zinazohitajika kwa kazi iliyopo, ili kuokoa token.

### B. Wakati wa kazi
- Fuata Maamuzi muhimu na Conventions zilizo hapa chini. Usizijadili upya bila sababu.
- Ukitaka kufanya kitu kinachopingana na faili hili, niulize kwanza.
- Kabla ya mabadiliko makubwa (kufuta files, kubadilisha database schema, kubadilisha stack, ku-install dependencies mpya), nieleze mpango kwa ufupi na usubiri nikubali.
- Kazi ikiwa na hatua nyingi, fanya hatua moja baada ya nyingine na uthibitishe kila moja inafanya kazi.
- Majibu yawe mafupi na ya moja kwa moja. Usirudie code nzima kama umebadilisha mistari michache tu.

### C. Ku-update faili hili (kiotomatiki)
- Kila unapokamilisha kazi kamili (feature, bug fix, refactor, au badiliko la muundo), update faili hili KABLA ya ku-commit, na mabadiliko yake yaingie kwenye commit ile ile.
- Sehemu za ku-update:
- Hali ilivyo sasa: ongeza kilichokamilika, ondoa kilichopitwa na wakati.
- Hatua zinazofuata: futa zilizokamilika, ongeza mpya, panga kwa kipaumbele.
- Maamuzi muhimu: ongeza uamuzi mpya pamoja na sababu (mstari mmoja).
- Bugs zinazojulikana: ongeza mpya, futa zilizotatuliwa.
- Stack / Muundo / Commands / Env vars: ikiwa zimebadilika.
- Usi-update kwa kila badiliko dogo (typo, mstari mmoja). Ni kwa kila kazi iliyokamilika tu.
- Nikisema "tumemaliza", fanya update ya mwisho, commit, push, kisha nionyeshe kwa ufupi ulichobadilisha.

### D. Ubora wa faili hili
- Andika hali ya sasa tu, sio historia ("leo tulifanya…" hapana).
- Lisizidi mistari ~200. Likikaribia, fupisha na ondoa maelezo yaliyopitwa na wakati.
- Usiguse sehemu ambazo hazijabadilika.
- KAMWE usiweke password, API keys, tokens, au data binafsi humu.

### E. Git
- Commit messages ziwe wazi, kwa mfano: feat: ongeza login ya Google, fix: rekebisha hesabu ya bei.
- Usi-push kwenye main moja kwa moja kama project inatumia branches. Angalia sehemu ya Conventions.
- Usi-commit .env au files zenye siri.

## 📌 Project ni nini
IGM Global Commerce Platform: soko la mtandaoni la wauzaji wengi (multi-vendor) la IGM Horizon Limited (mteja).
Wateja wananunua na kulipa, wauzaji wana maduka, wafanyakazi wa IGM wanasimamia. Inaanza Tanzania, kisha nchi nyingine.
Developer: JamiiTek. Jukwaa ni MOJA lenye dashboard na ruhusa tofauti kwa kila aina ya user, sio mifumo tofauti.

## 📦 Scope ya toleo la kwanza (kwa mujibu wa proposal)
- Mteja: kutafuta, cart, checkout, kulipa, kufuatilia order, malalamiko / return / refund.
- Muuzaji: kujisajili na uthibitisho, duka, bidhaa na stock, orders, mauzo na payouts.
- Admin: kuidhinisha wauzaji na bidhaa, orders, disputes, refunds (kwa idhini), ripoti.
- Mfumo: gateway moja (mobile money + kadi), historia ya kila order, proof of delivery, deni kwa kila muuzaji.
- Vifaa: website na Android app. AI ya muuzaji: anapopakia bidhaa, AI inapendekeza draft ya maelezo na kukagua ubora wa picha; muuzaji lazima athibitishe.
- Baadaye: iOS, AI ya wateja, akaunti za delivery partners, B2B, nchi nyingine.
- Ombi jipya la IGM: kufuatilia delivery live kama Bolt. Iko kwenye website kwa link ya dereva; kwenye app ni lazima, na bei na muda wa nyongeza havijaamuliwa.
- Requirements zenye namba (CART-1, ORD-3...): https://claude.ai/artifact/MAkRM8VYFNXjRjoCqbr9fn. Zenye alama "Proposed" na maamuzi D1-D10 bado hayajakubaliwa.

## 🛠️ Tech stack
- Backend: Python, Django (+ Django REST Framework kwa API ya app)
- Web: Django templates + HTMX + Tailwind
- Mobile: Flutter (Android sasa, iOS baadaye)
- Database: Supabase (Postgres)
- Hosting: Render
- Auth: Django (Supabase ni database tu). Muundo: modular monolith, hakuna microservices

## 📁 Muundo wa project
```
backend/config/     # settings (base, dev, test, production), urls, healthz
backend/accounts/   # custom User (simu + role), login kwa simu au email, akaunti; limits.py (vikomo vya majaribio), codes.py (code za SMS: kuthibitisha simu, password iliyosahaulika), two_step.py + middleware.py (hatua ya pili ya staff)
backend/notifications/  # sms.py: mkataba wa kampuni ya SMS na ya majaribio
backend/audit/      # AuditLog; tumia audit.services.record(). AppendOnlyModel = historia isiyobadilishwa
backend/approval/   # mzunguko wa idhini unaotumiwa na duka na bidhaa: submit, approve, reject, ReviewAdmin; money_admin.py = ukurasa wa staff wa pesa inayotoka (refund na payout)
backend/sellers/    # Shop, pin ya ramani, uthibitisho (NIDA/TIN), kurasa za muuzaji (/sell/, /shop/)
backend/catalog/    # Category, Product, ProductVariant, ProductImage; kurasa za muuzaji (/shop/products/) na za mteja (storefront.py: /, /search/, /products/, /shops/); images.py inasafisha picha; Product.objects.visible() = wanachoona wateja
backend/assistant/  # AI ya muuzaji: gemini.py (provider), drafting.py (maelekezo), services.py (vikomo); draft haihifadhiwi
backend/delivery/   # DeliveryRate (bei kwa mkoa) na Address (anwani za mteja)
backend/tracking/   # mzigo ulio njiani: Trip (link ya dereva, mahali pa mwisho), routes.py (kampuni ya njia), services.live() = kinachoonekana kwenye ramani
backend/orders/     # cart.py + cart_views.py (cart), summary.py (hesabu kwa kila duka), services.py (kuagiza na hatua zote) + views.py (checkout, orders za mteja), shop_views.py (orders za muuzaji, /shop/orders/), problems.py (mazungumzo ya tatizo), sales.py (takwimu za mauzo), attention.py (zilizochelewa) + admin.py (staff)
backend/payments/   # Payment (kila jaribio), provider.py (mkataba wa gateway), practice.py (ya majaribio, dev tu), services.py, kurasa za kulipa
backend/refunds/    # kumrudishia mteja pesa: requests.py (maombi), services.py (idhini na kutuma), admin.py
backend/payouts/    # kulipa maduka: accounts.py (namba ya kupokelea pesa), services.py (kuandaa, idhini, kutuma), kurasa za muuzaji (/shop/money/...)
backend/ledger/     # daftari la pesa: Entry (kutoka akaunti -> kwenda akaunti, append-only), services.balances(), "Your money" ya muuzaji (/shop/money/)
backend/reports/    # ripoti za IGM (/admin/reports/, staff tu): services.py (hesabu), chart.py (siku, wiki au mwezi), export.py (CSV ya mhasibu); haina table
backend/demo/       # maonyesho kwa mteja: data ya kubuni (`seed_demo`), settings ni config/settings/demo.py, Render inasoma render.yaml
backend/templates/  # base.html (mteja), base_seller.html (dashibodi), base_auth.html (kuingia), components (icon, field, choices...); templates za app ziko ndani ya app yake
backend/assets/     # app.css ya Tailwind; matokeo yake static/css/app.css yana-commit
backend/gunicorn.conf.py  # server ya production: inapakia code kabla ya mteja wa kwanza
backend/static/     # css, js, font (Figtree), img (picha halisi za Pexels, WebP), Leaflet na HTMX (vendor/)
backend/locale/     # tafsiri ya Kiswahili (.po na .mo zote zina-commit)
docs/               # MUONGOZO.md: mpango wa ujenzi na muundo kamili uliopangwa
.github/workflows/  # CI: ruff, migrations, tests kwenye Postgres, pip-audit
```

## ▶️ Jinsi ya ku-run
Ndani ya `backend/` (Python 3.13):
```bash
python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
python manage.py migrate && python manage.py createsuperuser
python manage.py load_categories    # mara moja tu, kwenye database mpya
python manage.py clear_guest_carts  # iendeshwe kila siku production: inafuta cart za wageni za zaidi ya siku 30
python manage.py cancel_expired_orders  # kila dakika 5 production: inafuta order zisizolipiwa na kurudisha stock
python manage.py clear_login_records  # kila siku production: inafuta majaribio ya login na code za zamani
python manage.py remove_two_step SIMU  # Admin aliyepoteza simu na code za akiba (wengine: action kwenye admin)
python manage.py check_payments     # kila dakika production: inauliza provider malipo yanayosubiri
python manage.py pretend_to_pay NAMBA_YA_ORDER   # dev tu: order inakuwa "Paid" bila pesa
python manage.py runserver          # /admin/ na /healthz
python manage.py test --settings=config.settings.test
ruff check . && ruff format .
npm ci && npm run css               # kila ukibadilisha class za Tailwind (css:watch wakati wa kazi)
python manage.py draft_product picha.jpg --notes "..." --language sw   # jaribu AI; inahitaji GEMINI_API_KEY
# Baada ya kuongeza maandishi ya UI (inahitaji gettext; kagua zilizowekwa alama "fuzzy"):
python manage.py makemessages -l sw --ignore=.venv --ignore=node_modules && python manage.py compilemessages --ignore=.venv --ignore=node_modules
```

## 🔑 Environment variables
Mfano: `backend/.env.example`. Values hazikai kwenye git.
- DJANGO_SETTINGS_MODULE: `config.settings.dev` au `config.settings.production`
- SECRET_KEY: siri ya Django (lazima production)
- DATABASE_URL: Postgres ya Supabase, session pooler (tupu kwenye dev = SQLite)
- ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS: domains za production
- DEMO_PASSWORD: password ya akaunti zote za maonyesho (config.settings.demo tu; Render inaitengeneza)
- MAP_TILES, MAP_ATTRIBUTION (hiari; tupu = OpenStreetMap)
- S3_ENDPOINT, S3_REGION, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY: Supabase Storage (S3 ya Supabase). S3_ENDPOINT tupu = picha zinakaa kwenye disk
- ORS_API_KEY (hiari; njia na muda wa kufika kutoka OpenRouteService. Tupu = makadirio ya umbali, bila mstari wa njia)
- GEMINI_API_KEY (hiari; tupu = AI imezimwa), GEMINI_MODEL, AI_MONTHLY_LIMIT

## 🧭 Maamuzi muhimu
- Jukwaa moja lenye role-based permissions, kwa sababu mteja hataki mifumo iliyotengana.
- Muuzaji haoni kamwe orders, wateja au fedha za muuzaji mwingine.
- Provider wa nje (malipo, SMS, delivery, AI) wawekwe nyuma ya interface inayobadilishika, kwa sababu mteja hataki kufungwa na mmoja.
- Malipo na callbacks ni idempotent, kuzuia order au malipo mara mbili.
- Malipo ya mteja yanashikiliwa hadi athibitishe kupokea bidhaa, kwa kila duka peke yake; ndipo muuzaji analipwa (sharti la IGM). Muuzaji kusema "delivered" hakuachilii pesa. Asipothibitisha: akumbushwe siku 3, kisha staff waamue; pesa haziachiliwi zenyewe.
- Refund, payout, kubadili bank details na kusimamisha akaunti lazima ziidhinishwe na binadamu (AI haiamui).
- Audit log kwa vitendo muhimu, dev/staging/production zimetenganishwa.
- Mpangilio: backend + website, kisha Android ya mteja, iOS baadaye; kwa sababu app inategemea API na bidhaa zilizowekwa kupitia web.
- Rejea ya kazi ni proposal na maelekezo ya mteja. Rasimu ya mkataba ya 19 Des 2026 ISITUMIKE, kwa sababu ilikuwa na makosa na imerekebishwa.
- Django 5.2 LTS (sio 6.x), kwa sababu ina support hadi 2028.
- Simu (+255...) ndiyo utambulisho mkuu wa user na email ni hiari, kwa sababu wateja wengi wanatumia simu.
- Role moja kwa kila user; ADMIN pekee ndiye superuser (database inalazimisha). Akaunti zinazimwa, hazifutwi.
- Usajili wa muuzaji ni mfupi (jina, simu, email, password), kwa sababu mchakato mrefu unawakimbiza; NIDA inaombwa anapoomba idhini ya duka.
- Simu inathibitishwa kwa SMS mteja anapoagiza mara ya kwanza na muuzaji anapoomba idhini, sio wakati wa kujisajili, ili tusiwakimbize watu wala kulipia SMS za wasionunua. Namba mpya inaanza kutumika ikithibitishwa tu.
- Login: makosa 5 kwa akaunti kutoka mtandao mmoja (20 kutoka popote) ndani ya dakika 15; kikomo cha mtandao ni kikubwa (50) kwa sababu mitandao ya simu inawapa wateja wengi IP moja. SMS: 5 kwa namba kwa siku.
- Staff na Admin wanahitaji code ya app (TOTP) baada ya password, kila saa 12. Hawawezi kubadilisha password kwa SMS (namba inaweza kuibwa); Admin anawabadilishia. Siri ya TOTP inatokana na SECRET_KEY: ikibadilishwa, staff wote wanaanza upya (`remove_two_step`).
- `SMS_PROVIDER` tupu (production) = hakuna simu inayothibitishwa, kwa hiyo hakuna anayeagiza. Dev na maonyesho: code inaonekana kwenye ukurasa, na `STAFF_TWO_STEP` imezimwa.
- Muuzaji ana duka moja, la rejareja au jumla. Jumla = kiwango cha chini kwa kila bidhaa; quotations ni baadaye.
- Anaandaa duka na bidhaa zikiwa zimefichwa wakati anasubiri idhini.
- Bei na stock ziko kwenye variant (size/rangi); kila bidhaa ina angalau variant moja.
- Kila bidhaa inakaguliwa na IGM. Bei, stock, size/rangi na kiwango cha chini ni huru; jina, maelezo, category au picha vikibadilika inarudi kwenye ukaguzi na kufichwa.
- Categories zinaundwa na IGM pekee, zina jina la Kiingereza na Kiswahili. Za kuanzia zinapakiwa mara moja kwa `load_categories`; baada ya hapo zinabadilishwa kwenye admin tu.
- Picha 1-6 (JPG/PNG/WebP, hadi 10 MB) zinaandikwa upya kama WebP 1600px + ya kati 800px (kurasa za mteja) + thumbnail 400px; EXIF inaondolewa kwa sababu ina GPS ya muuzaji.
- Picha ziko Supabase Storage kupitia S3 API (`config/buckets.py`, django-storages): bucket `products` ni public na browser inazipata moja kwa moja; `private` (ushahidi) inapita kwenye view inayokagua ruhusa.
- Kuongeza bidhaa ni ukurasa mmoja (sio miwili kama michoro), na picha zinapunguzwa kwenye browser hadi 1600px, ili muuzaji asitumie data nyingi wala kupakia mara mbili.
- Bidhaa mpya inatumwa IGM moja kwa moja duka likiwa limekubaliwa; kabla ya hapo inabaki draft na muuzaji anaituma mwenyewe baadaye.
- Mapendekezo ya AI hayahifadhiwi kwenye bidhaa hadi muuzaji ayathibitishe.
- AI ni Gemini free tier wakati wa kujenga, kwa sababu ni bure; tukipata wateja wengi tunalipia. Model ni gemini-3.5-flash-lite (sekunde 1-2); 3.8-flash ina Kiswahili bora lakini ilichukua sekunde 35+. Free tier inaruhusu maombi 15 kwa dakika. Free tier: Google inaweza kutumia na kusoma picha na maelezo yaliyotumwa, kwa hiyo tusitume data binafsi.
- Ramani ni Leaflet + OpenStreetMap wakati wa kujenga, kwa sababu ni bure bila key; server yao ni ya matumizi madogo.
- Pin ya duka si lazima, na inahifadhiwa tu ukikuza ramani hadi mtaa. Aliyechagua "area only": mteja (ukurasa au API) anapata `Shop.public_location` tu, iliyokadiriwa kwa karibu kilomita moja.
- Vikomo vya AI: maombi 10 kwa siku kwa kila duka, na kikomo cha mwezi kwa mfumo mzima; yaliyoshindwa yanahesabiwa.
- Muonekano: soko la kisasa, safi na jeupe; picha halisi tu (Pexels, leseni ya bure), kamwe michoro, kwa sababu William aliukataa muonekano wa khanga kuwa kama cartoon. Logo ni ngao ya IGM (`components/logo.html`), kamwe neno "IGM" peke yake; tai wa logo (`.on-brand`) ndiye pambo pekee kwenye maeneo ya bluu. Pembe ni ndogo (vitufe 8px, kadi 10px, zimewekwa kwenye `@theme`), vichwa vikubwa. Ukurasa uwe na uhai (picha kuu zinazobadilishana, mstari wa bidhaa unaotembea, `.reveal`), lakini kila mwendo uheshimu "reduce motion" na uwe na kitufe cha kusimamisha. Class za pamoja ziko `assets/app.css`; ukurasa mpya uzitumie, na ufanye kazi kwenye simu na kompyuta. Kila ukurasa mkuu uwe na eneo la bluu (`.on-brand`) au picha juu, picha za bidhaa kwenye orodha, na kadi nyeupe juu ya `bg-surface`; masanduku matupu yenye mistari yamekataliwa na William.
- Kasi: kila ukurasa chini ya sekunde 0.5 kwenye 4G ya kawaida (ombi la William). Picha ndogo kwanza, kubwa inafuata; browser inapakua ukurasa kabla hujabonyeza (speculation rules, kurasa za soko tu); Render na Supabase ziwe region moja, na Render isiwe plan inayolala.
- Kuweka kwenye cart hakuondoi mteja kwenye ukurasa: `cart.js` inaonyesha taarifa (`orders/_toast.html`). Kitufe cha + kwenye kadi kipo kwa bidhaa yenye chaguo moja tu.
- Utafutaji: mapendekezo wakati anaandika, na neno lililokosewa linasahihishwa (`catalog/search.py`, difflib na cache ya dakika 10; soko likikua sana tumia pg_trgm). Alizotafuta mteja zinabaki kwenye browser yake.
- Kufuatilia mzigo: duka likibonyeza "Sent" linapata link ya kumtumia dereva (hana account wala app); link ndiyo ruhusa, kwa hiyo haiko kwenye admin wala audit. Mteja huyo, duka hilo na staff ndio wanaona ramani. Mahali pa mwisho tu panahifadhiwa, na `change_status` inafuta safari mzigo ukifika. Website inahitaji ukurasa wa dereva uwe wazi; app itaondoa kikomo hicho.
- Pin ya nyumbani (anwani na order) si lazima; bila hiyo mteja anaona gari bila muda. Kampuni ya njia inapokea pointi mbili tu, na inaulizwa kila dakika 2 mteja akitazama; ikishindwa tunatumia makadirio.
- Muda wa kufika dukani ni makadirio ya browser (umbali x 1.3), sio njia halisi; "Directions" inafungua Google Maps.
- Mteja anatazama na kutafuta bila kuingia. Umbali hadi kwenye maduka unahesabiwa kwenye browser yake; mahali alipo hapatumwi kwetu.
- Bei ya delivery ni mbili kwa kila mkoa (kutoka duka la mkoa huohuo, na la mkoa mwingine), inatozwa mara moja kwa kila duka. Staff wanaiweka kwenye admin; mkoa usio na bei haupelekewi.
- Cart haishikilii stock. Bidhaa yenye stock chini ya kiwango cha chini cha kuuza inahesabika imeisha.
- Order = malipo moja; kila duka lina ShopOrder yake yenye status yake. Order inahifadhi nakala ya anwani, majina na bei, ili mabadiliko ya baadaye yasiiguse.
- Kuagiza kunapunguza stock hapo hapo; isipolipiwa ndani ya dakika 15 inafutwa na stock inarudi. Hatua inabadilishwa kwa `orders.services.change_status` tu.
- Muuzaji anaona order baada ya kulipiwa tu, na sehemu yake pekee. Anaweza kufuta hadi kabla ya kufunga mzigo; stock inarudi, isipokuwa akisema bidhaa imeisha.
- Mteja anafuta sehemu ya duka hadi kabla ya kufungwa. Akithibitisha kabla duka halijasema "Delivered", hatua zote mbili zinaandikwa kwa jina lake.
- "Delivered" inahitaji picha au jina la aliyepokea. Picha iko storage ya "private" na inaonekana na mteja huyo, duka hilo na staff tu.
- Staff wanakamilisha order kwa sababu iliyoandikwa, pale tu ina tatizo au mteja amepitisha muda wa kuthibitisha; na wanaifuta duka likipitisha muda wa kukubali au kutuma. Muda wa kuchelewa uko admin ("Order deadlines"), Admin pekee anaubadilisha.
- Order inakuwa "Paid" kwa `mark_paid` tu, baada ya sisi kumuuliza provider; ujumbe wake unatufanya tuulize tu, hatuuamini.
- Pesa isiyohitajika (order imefutwa, imelipwa mara mbili, kiasi si sahihi) inakuwa "review" na inarudishwa kwa refund. Majaribio 5 kwa order; kuanza kulipa kunashikilia bidhaa angalau dakika 5.
- Provider anawekwa kwa `PAYMENT_PROVIDER` kwenye settings; production ni tupu (malipo yamefungwa) hadi gateway halisi iunganishwe.
- Pesa inahama kwenye daftari ndani ya `change_status` tu: Paid = held, Completed = commission + ready (na refund ya tatizo), Cancelled = to_refund. Nje ya hapo ni refund au payout ikitumwa. Kosa linarekebishwa kwa mstari mpya.
- Commission inakatwa kwenye bidhaa tu, sio delivery; Admin anaweka asilimia moja kwenye admin (default 0), na order inahifadhi nakala ya siku ya kuagiza.
- Refund: order iliyolipiwa ikifutwa, ombi la pesa yote linajitengeneza; la tatizo, staff wanaandika kiasi. Admin asiye mwandaaji anaidhinisha, staff wanatuma na kuandika namba ya muamala. Pesa inarudi kwenye namba iliyolipa. Za kufutwa hazikataliwi, kwa sababu ni pesa ya mteja.
- Ripoti zinasoma pesa kutoka kwenye daftari. Mauzo = bei ya bidhaa za orders zilizolipiwa kipindi hicho, bila delivery wala zilizofutwa; commission na refund zinahesabiwa siku pesa ilipohama. CSV haina jina wala simu ya mteja, na kuipakua kunaandikwa kwenye audit log.
- Payout: mara moja kwa wiki staff wanaandaa kwa maduka yote kwa kitufe kimoja; Admin asiye mwandaaji anaidhinisha, staff wanatuma na kuandika namba ya muamala (au sababu ikishindikana, pesa inarudi kuwa tayari). Kiwango cha chini TSh 10,000, kinabadilishwa admin ("Payout rules").
- Kila payout imefungwa na orders zake (`ShopOrder.payout`), na duka lina payout moja inayoendelea; hivyo order hailipwi mara mbili.
- Namba ya kupokelea pesa: muuzaji anathibitisha kwa nywila, Admin anaidhinisha. Mpya ikikaguliwa malipo yanasimama, ili mwizi wa akaunti asielekeze pesa kwake.
- Mazungumzo ya tatizo (mteja, duka, IGM; picha 3 kwa ujumbe) hayafutwi wala kubadilishwa, kwa sababu ni ushahidi.
- Mteja haagizi kama jumla aliyoiona imebadilika; anaonyeshwa mpya kwanza.
- Muuzaji akihifadhi stock, mfumo unaongeza au kupunguza tofauti aliyoiandika, ili asifute mauzo yaliyoingia ukurasa ukiwa wazi.
- Maonyesho yako Render (free, Frankfurt) kwa data ya kubuni na malipo ya majaribio, kwenye database yake (ya Render, au project ya Supabase ya demo pekee), ili yasichanganywe na production. Haijifanyii deploy yenyewe; database ya bure ina muda wa kuisha. `seed_demo` inaendeshwa nyuma ya gunicorn (start command iko `render.yaml`), kwa sababu ikisubiriwa Render inakata tamaa kabla port haijafunguka.
- App mpya ya Django inaundwa pale kazi yake inapojengwa, sio kabla.

## 📐 Conventions
- Lugha ya UI: Kiingereza ni default hata kwa simu ya Kiswahili (`config/middleware.py`); mtu anachagua Kiswahili mwenyewe. Maandishi yote ya UI yapite kwenye gettext.
- Usitangaze kwenye kurasa kwamba pesa ya mteja inashikiliwa (uamuzi wa William): itaelezwa kwenye Terms and Conditions. Inabaki pale tu ina maana kwa kitendo: mteja anapothibitisha kupokea, na ukurasa wa pesa wa muuzaji.
- Ushirikiano: eleza mpango na umwachie William maamuzi kabla ya code; andika sehemu ndogo; onyesha na ueleze code baada ya hapo.
- Code: safi na rahisi kusoma, functions fupi, comments pale tu sababu haionekani, hakuna kitu cha "baadaye".
- Sheria za biashara zinakaa kwenye `services.py` ya app.
- Muundo: mobile-first, ufanye kazi kwenye internet ya polepole. Ukurasa mpya upimwe kasi kabla ya kukamilika.
- Rangi za brand (kutoka logo): bluu #000EB4, njano #FDD401, nyeupe, nyeusi.
- Git: kazi kwenye branch, kisha PR kwenda main.
- Usalama: OWASP Top 10; hakuna secrets kwenye code; test data ni ya kubuni tu, kamwe data halisi.
- Libraries: tumia zenye leseni huru (MIT, BSD, Apache); epuka GPL/AGPL (LGPL kama psycopg ni sawa).
- Epuka: backdoors, kill-switches, admin za siri, telemetry isiyotangazwa.

## ✅ Hali ilivyo sasa
Imekamilika:
- Msingi wa Django: settings, User na roles, audit log, health check, tests, CI.
- Muuzaji: kufungua account, duka, kuomba idhini, ukaguzi wa staff kwenye admin na kurasa zake: kujisajili, login, duka na pin, home, NIDA.
- Usalama wa akaunti: vikomo vya majaribio, kuthibitisha na kubadilisha simu, "Forgot your password?", hatua ya pili ya staff na code za akiba.
- Bidhaa: categories, variants, picha, ukaguzi wa staff, na kurasa za muuzaji: orodha (utafutaji na vichujio vya hali), kuongeza, bei na stock, picha, kubadilisha maelezo.
- Mteja: mwanzo, utafutaji wenye vichujio, ukurasa wa bidhaa (zenye kufanana), maduka ya karibu kwenye ramani, na akaunti (taarifa, nywila, anwani).
- Cart (bila account, inaunganishwa mteja akiingia) na kuagiza: mteja kujisajili, anwani, checkout, orders zake, kufuta na kurudisha kwenye cart.
- Kulipa kwa mobile money kwa provider wa majaribio: kusubiri jibu, kujaribu tena, na malipo ya kukaguliwa na staff. Daftari la pesa: muuzaji anaona zilizoshikiliwa na zilizo tayari, staff wanaona pesa yote iko wapi.
- Orders za muuzaji: orodha, kukubali, kufunga, kutuma, "Delivered" yenye ushahidi, kufuta kwa sababu. Dashibodi: mauzo ya siku 30, grafu ya siku 14, zinazouzika zaidi, zilizoisha.
- Kufuatilia: mteja anaona hatua, anathibitisha, anaripoti tatizo kwa picha na kuandikiana na duka, au kufuta; staff wana orodha ya vinavyosubiri, utafutaji wa orders na zilizochelewa.
- Kufuatilia mzigo kwenye ramani: ukurasa wa dereva, ramani hai ya mteja na duka, pin kwenye checkout. Dev na maonyesho zina kitufe cha safari ya mfano. OpenRouteService halisi haijaitwa bado.
- Refund: maombi, idhini ya Admin, kutuma, na mteja kuona namba ya muamala. Kutuma pesa kwenyewe kunafanywa na staff nje ya mfumo hadi gateway ije.
- Payout: namba ya muuzaji na idhini yake, kuandaa, kuidhinisha (nyingi kwa pamoja), kutuma; muuzaji anaona malipo na orders zake.
- Ripoti za IGM: mauzo, commission na refund dhidi ya kipindi kilichopita, grafu, maduka, bidhaa na mikoa inayoongoza, utendaji wa maduka, na CSV kwa Excel.
- AI ya muuzaji: draft, ushauri wa picha, maswali, vikomo, na kitufe kwenye ukurasa wa kuongeza bidhaa. Maelekezo yamepimwa na Gemini halisi; `gemini.py` yenyewe bado haijaitwa kwa key halisi.

Inaendelea:
- Maonyesho yako hewani: https://igm-global-commerce.onrender.com (Render na Supabase mpya za William; Claude hana access ya Render hiyo, William ndiye ana-deploy). Kurasa za wazi zimekaguliwa; za ndani bado. Kurasa zenye database ni sekunde 1-1.6 kwa sababu Supabase haiko Frankfurt; William ameamua kuendelea hivyo kwa maonyesho, production iwe region moja.
- Muonekano mpya uko kwenye kurasa zote, pamoja na za kuingia, akaunti, orders, muuzaji na staff; William ameukubali, IGM bado. Logo ni SVG iliyochorwa upya kutoka picha ya William; IGM wakiwa na file asili (AI/SVG), ibadilishwe. Kurasa za staff ni Django admin iliyovalishwa `static/css/admin.css` na `templates/admin/`.

## 🐛 Bugs zinazojulikana
- Pillow 13.0.0 ina CVE-2026-137940 (haitugusi: hatutumii ImageMath wala TIFF). Ikitoka fix, sasisha na uondoe `--ignore-vuln` kwenye CI.

## 🎯 Hatua zinazofuata (kwa kipaumbele)
Mpango kamili, ratiba na kiwango cha ubora: `docs/MUONGOZO.md` (soma sehemu inayohusu kazi iliyopo).
1. Kuendesha `draft_product` kwa key halisi na picha za bidhaa za Tanzania, kuthibitisha `gemini.py`.
2. IGM wakague categories za kuanzia (`catalog/starting_categories.py`) na waidhinishe muonekano wa muuzaji na mteja.
3. Kuweka ORS_API_KEY na kujaribu njia halisi kwa simu barabarani; kuthibitisha masharti yao ya biashara na kikomo cha siku, na kuchagua provider wa ramani wa kulipia (LAZIMA kabla ya online).
4. Kujaribu bucket ya `private` kwa ushahidi halisi (`products` inafanya kazi kwenye maonyesho) na kuzima Data API ya Supabase (LAZIMA kabla ya online).
5. Kuamua AI ya kulipia na kuandika sera ya faragha na Terms and Conditions (ikieleza pesa kushikiliwa, refund na return; mwanasheria azikague) (LAZIMA kabla ya online).
6. Kuunganisha kampuni ya SMS (class moja kwenye `notifications/`), na siku ya kwanza Render kuthibitisha kuwa header ya CF-Connecting-IP inafika na haiwezi kughushiwa (`CLIENT_IP_HEADER`) (LAZIMA kabla ya online).
7. William akague requirements, kisha IGM wajibu maamuzi D1-D10 yaliyomo.
8. Kuanzisha maombi ya nje: payment gateway, Google Play (organization), SMS.
9. Malipo, mpango umekubaliwa na William: kilichobaki ni gateway halisi na kadi. Mwanasheria au BoT waulizwe kama IGM inaweza kushikilia pesa (LAZIMA kabla ya online). Kisha ujumbe wa SMS (kumkumbusha mteja kuthibitisha). Majibu ya IGM ya D1-D4 yanaweza kubadilisha bei na muda.
10. IGM watoe bei halisi za delivery za kila mkoa na asilimia ya commission (LAZIMA kabla ya online).
11. Kurudisha bidhaa (return): kipengele cha mwisho cha website kisichohitaji watu wa nje. Kisha API ya app na Android.
12. Kubaliana na mteja lini repo itahamishiwa IGM.

Ilisasishwa mwisho: 2026-12-29 (Claude ataisasisha kila update).
