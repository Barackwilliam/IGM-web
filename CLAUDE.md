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
- Vifaa: website na Android app.
- Baadaye: iOS, AI assistants, akaunti za delivery partners, B2B, nchi nyingine.
- ⚠️ Mipaka hii bado inagongana na mkataba na maelekezo ya mteja (angalia Bugs/Migongano).

## 🛠️ Tech stack
BADO HAIJAKUBALIWA. Usianze code kabla stack haijakubaliwa.
Pendekezo: Django + Django REST Framework, PostgreSQL, Django templates + HTMX + Tailwind (web),
Flutter (Android sasa, iOS baadaye), Render (hosting). Modular monolith, hakuna microservices.

## 📁 Muundo wa project
Bado hakuna code.

## ▶️ Jinsi ya ku-run
Bado hakuna.

## 🔑 Environment variables
Bado hakuna. Majina tu yataandikwa hapa; values hazikai kwenye git.

## 🧭 Maamuzi muhimu
- Jukwaa moja lenye role-based permissions, kwa sababu mteja hataki mifumo iliyotengana.
- Muuzaji haoni kamwe orders, wateja au fedha za muuzaji mwingine.
- Provider wa nje (malipo, SMS, delivery, AI) wawekwe nyuma ya interface inayobadilishika, kwa sababu mteja hataki kufungwa na mmoja.
- Malipo na callbacks ni idempotent, kuzuia order au malipo mara mbili.
- Refund, payout, kubadili bank details na kusimamisha akaunti lazima ziidhinishwe na binadamu (AI haiamui).
- MFA kwa staff, audit log kwa vitendo muhimu, dev/staging/production zimetenganishwa.

## 📐 Conventions
- Lugha ya UI: bado haijaamuliwa (Kiswahili / Kiingereza).
- Muundo: mobile-first, ufanye kazi kwenye internet ya polepole.
- Rangi za brand (kutoka logo): bluu #000EB4, njano #FDD401, nyeupe, nyeusi.
- Git: kazi kwenye branch, kisha PR kwenda main.
- Usalama: OWASP Top 10; hakuna secrets kwenye code; test data ni ya kubuni tu, kamwe data halisi.
- Mkataba (rasimu): library yoyote ya nje inahitaji idhini ya maandishi ya mteja; GPL/AGPL marufuku; SBOM itunzwe.
- Epuka: backdoors, kill-switches, admin za siri, telemetry isiyotangazwa.

## ✅ Hali ilivyo sasa
Imekamilika:
- Nyaraka za mteja zimesomwa (maelekezo, proposal, rasimu ya mkataba).

Inaendelea:
- Kukubaliana scope na mkataba na mteja. Hakuna code.

## 🐛 Bugs zinazojulikana / Migongano ya kutatua
- Repo ni PUBLIC na iko kwenye akaunti binafsi; mkataba unataka repo private chini ya IGM.
- Scope: mkataba unajumuisha iOS, AI na moduli zote; proposal inaziweka baadaye. Proposal yenyewe inasema
  "features zote za document yako" na pia inazitaja AI kwenye summary.
- Malipo: proposal ina awamu 40/30/30; mkataba unalipa baada ya kukubali milestones ambazo hazijaandikwa.
- Mkataba unataja milestones, warranty period, notice, Schedule C na Schedule D ambazo hazipo.

## 🎯 Hatua zinazofuata (kwa kipaumbele)
1. Fanya repo private, kisha push.
2. Rekebisha mkataba (scope, milestones, schedules) na upitiwe na mwanasheria kabla ya kusaini.
3. Kubali tech stack.
4. Wiki 1: requirements specification. Wiki 2: system design na screen designs (idhini ya mteja kabla ya code).
5. Wiki 3-7: development. Wiki 8: testing. Siku 30 baadaye: maintenance na Google Play.

Ilisasishwa mwisho: 2026-12-26 (Claude ataisasisha kila update).
