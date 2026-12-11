# NeVA: the source (catalogue L03)

Research of 2026-12-11. The README of this repo has the same text and the decisions.


- 38 hosts in all: the 36 house sites linked from https://neva.gov.in/Home/NeVA (2026-12-11), plus `jhla` (Jharkhand) and
  `jkla` (J&K), which civic-officials reads. The catalogue counts 78 hosts: each house also has a `cms<house>` host, which is the
  login of the house staff. This family does not use those hosts.
- The house sites answer the box (an Indian IP) and GitHub runners with no proxy. `neva.gov.in` itself answers only from India (it is not used).
- No login, no captcha. The pages are ASP.NET; the site keeps the house and the language in a session cookie. The first request
  to the home page sets it. Without it, the dates call gives an empty list.
- The family reads the HTML fragments that the site's own pages load:

| Call | Gives |
|---|---|
| `/Questions/FetchDataList?LstItem=0&Type=0` | the assemblies of the house (a `<select>`) and the sessions of the current assembly |
| `/Questions/SessionList?AssemblyId=A` (JSON) | the sessions of an assembly |
| `/Home/SessionChangeNew?AssemblyId=A&SessionId=S` (JSON) | the sitting dates of a session |
| `/Home/DigitalLibrarySearchList?AssId&SessId&filterType=0&sesiondatetid=D` | all questions of a sitting (`filterType` is the question type: 0 all, 1 starred, 2 unstarred, 3 short notice) |
| `/Business/FetchDataListLobBySearch?AssId&SessId&SessDateId=D` | the list of business |
| `/Business/FetchDataListPapersToBeLaidBySearch?...` | the papers laid |
| `/Business/FetchDataListVerbatimDebatesBySearch?AssId&SessId&SessDateId` | the debate PDF |
| `/Home/ChangeInEngCulture?lang=7C4F28F6-...&langCulCode=en-US` | English labels and dates ("07/Dec/2026") |

- The PDFs are on one shared host, `cms.neva.gov.in/NeVA/<STATE>/FileStructures/...`.
- The houses fill the system in different amounts. Himachal (hpvs) and Bihar (bla) give full question lists with answer PDFs.
  Some houses list sessions but no questions. The first full run will give the counts per house.
- Terms: the copyright policy of neva.gov.in says: "Contents of this website may not be reproduced partially or fully, without
  due permission from Ministry of Parliamentary Affairs, Government of India. If referred to as a part of another website, the
  source must be appropriately acknowledged." So the records stay in private storage, except during the full run (trideep's decision). Reports cite NeVA as the source.


## Facts found during the full run (2026-12-11)

- All house sites resolve to one IP (45.127.75.72). The PDFs are on `cms.neva.gov.in` (45.127.75.73).
- Puducherry links name `neva.gov.in`, which gives 404. Some of these files are on `cms.neva.gov.in`.
- In a sample of 150 PDF links, 15 gave 404. The mean size of the 135 PDFs was 2.31 MB.
- The text layer of many PDFs is wrong: fonts without a Unicode map, old fonts (Kruti Dev, Latin-1 Tamil), broken maps
  (U+FFFD, doubled vowel signs) and text in drawing order. `pdf_text.py` checks each page and uses OCR when needed.
