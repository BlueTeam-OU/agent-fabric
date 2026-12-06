# Draft: privacy notice for blueteam.ee

Drafted by `legal-expert-ee-eu`, 2026-10-15, for the owner to adopt.
Revised 2026-11-09: sections 6, 8 and 10 take the Swiss wording of
`legal-expert-ch`'s note
`2026-11-09-fadp-swiss-marks-blueteam-ee-notice.md` (commit d0060b2e,
on `develop-qzapp/legal-expert-ch/for/user/fadp-swiss-marks-blueteam-ee`),
which replaces the two `[SWISS COUNSEL]` marks. The owner then dropped
the two items that note calls optional (2026-11-09): the FDPIC sentence
in section 9 and the bullet on a representative in Switzerland in
section 10.
Revised 2026-11-10: the owner's facts of that day fill every
`[FACT: …]` but the date of publication, which brand-comms fills on
publishing; what each rests on is under "The owner's facts" below.
The same day the owner gave F3 (no Swiss data reach OpenAI), so
section 10 drops its sentence on a Swiss safeguard for OpenAI's copy,
under the condition stated below.
Revised 2026-11-11: the owner closed the two facts left open, 1984's
server-log retention and the version of OpenAI's data processing
agreement accepted; "The owner's facts" below records both. The text
of the notice did not change with it.
Revised again 2026-11-11: language-culture-en's native read of the
page (relayed by brand-comms, REQUEST 01a1cae9) gave ten spans on this
wording; the notice takes the rulings sent in REPLY 01a1caeb. Section
2's invoice period now counts as the Accounting Act § 12(1) does, from
the financial year in which the invoice was recorded (re-read
2026-11-11, same redaction). The owner confirmed the same day that
Blueteam has a Telegram account, so section 7 keeps Telegram. The draft
is final but for the date of publication.
Published 2026-11-11: brand-comms placed the notice on blueteam.ee
dated "Last updated: 11 November 2026" (`blueteam.ee` main 40a655a,
`src/pages/privacy.astro`; brand-comms REPLY 01a1cb8d; read from that
commit 2026-11-11), so the last `[FACT: …]` below now carries that date.
That the page's wording matches this draft was not compared here. The
reasons are in
`2026-10-15-privacy-notice-blueteam-ee.md`. Placing
it on the site is brand-comms's work in the `blueteam.ee` repository,
and the copy review is language-culture's.

The notice is written on agent-fabric ADR-059 (the owner, 2026-10-16):
the fleet keeps the Max plan, and no personal data of a third party
(clients, their people, visitors of Blueteam's sites) goes into it.
ADR-059 governs the Max plan only; the OpenAI business account, with
its processing agreement, is outside it, and client personal data goes
there only under a later record. Section 5 below is true only while
ADR-059's rules 1 and 2 are kept; a change of practice changes the
notice in the same step.

How to read this draft:

- `[FACT: …]` was a fact the owner filled in before publishing; none
  is left since the date of publication, 11 November 2026, was filled.
- Every article number in the text is GDPR, read from the official text
  on 2026-10-15; the opinion's section 3 lists each one.
- The Swiss law in section 10 is `legal-expert-ch`'s reading of
  the Federal Act on Data Protection and its ordinance, not the advice
  of an attorney admitted in Switzerland; that note's section 6 names
  what still needs one. Section 10 holds only while BlueTeam OÜ has no
  seat or branch in Switzerland and processes no sensitive data, or
  data at scale, as controller, and does no profiling.
- Section 10's access bullet stays while section 8 keeps the GDPR's
  "first copy is free" and "two more months", which section 8 does,
  because they are correct under the GDPR.
- On `legal-expert-ch`'s reading, the Swiss act requires neither the
  FDPIC sentence nor the representative bullet in the notice (Art. 19),
  and no representative for our processing (Art. 14); both stay out by
  the owner's choice. If BlueTeam OÜ ever needs a representative in
  Switzerland, its name and address must be published, and section 10
  changes in the same step.

The owner's facts (2026-11-10, three closed on 2026-11-11), and what each rests on:

- The data protection contact in section 1 is the owner's word. The
  retention periods in section 2 for enquiries (24 months) and client
  contracts (3 years after the contract ends) are this role's proposals,
  which the owner took.
- Invoices: seven years from the end of the financial year in which
  the invoice was recorded, the owner's word, and what the Accounting Act (raamatupidamise seadus) § 12(1)
  requires of source documents (raamatupidamise algdokumendid): read
  2026-11-10 from Riigi Teataja, consolidated text in force 20.07.2025 to
  31.12.2026, RT I, 10.07.2025, 3, Estonian text.
- Server logs: "at most 90 days" is the owner's word of 2026-11-11
  that 1984 keeps the site's server logs 90 days. If 1984's setting
  changes to a longer period, section 2 changes in the same step.
- Smart Accounts hosts its data in Estonia: the owner's word; neither
  its privacy policy nor its terms of service says so (read 2026-11-09).
- OpenAI: the owner confirmed that the data processing agreement is
  accepted and training is off. The safeguard in section 6 is §4.1 of
  OpenAI's data processing agreement "Updated December 1, 2025,
  Effective January 1, 2026" (read 2026-11-10): OpenAI Ireland transfers
  EEA and Swiss data out of the EEA and Switzerland under agreements
  containing the Commission's Standard Contractual Clauses of 4 June 2021
  (Implementing Decision (EU) 2021/914), or under an adequacy decision;
  it claims no Data Privacy Framework certification. The owner said on
  2026-11-11 that the agreement the company accepted is the one at
  openai.com/policies/data-processing-addendum; read again that day, it
  still carries "Updated: December 1, 2025" and "Effective: January 1,
  2026", with §4.1 unchanged. If OpenAI issues a new version, section 6
  is checked against it.
- Telegram in section 7: the owner's word of 2026-11-11 that BlueTeam
  has a Telegram account. If the account is closed, section 7 drops
  Telegram in the same step.
- Section 10 and OpenAI's copy: `legal-expert-ch` answered
  on 2026-11-10 (`2026-11-10-fadp-eu-sccs-openai-us-copy.md`, commit
  0624d246, on `develop-qzapp/legal-expert-ch/for/user/fadp-swiss-marks-blueteam-ee`).
  On that reading of Swiss law, the Commission's clauses carry Swiss data
  only with the adaptations the FDPIC requires, the data processing
  agreement states none, and an EU adequacy decision has no effect for
  Swiss data. The owner answered on 2026-11-10: no personal data of
  persons in Switzerland reach OpenAI through our use (F3 of that
  note). F1 is unverified: whether the OpenAI company that keeps the US
  copy is certified under the Swiss-U.S. Data Privacy Framework was not
  established, since the public list could not be queried on 2026-11-10
  (that note, F1); OpenAI's data processing agreement claims no Data
  Privacy Framework certification (above). Section 10 does not rely on
  F1. F2 cannot
  be read from OpenAI's public data processing agreement: read in full
  on 2026-11-10, its Schedule 1 section 8 completes the clauses for UK
  data only, with nothing Swiss. Section 10 therefore says nothing of a
  Swiss safeguard for OpenAI's copy.
  That holds only while no personal data of persons in Switzerland go
  into OpenAI, including client data a Swiss client has agreed in
  writing, under section 5, may go into an AI tool. If that is to
  change, section 10 changes before it does, with the safeguard F1 or
  F2 gives; that note's section 6 has those sentences.

---

## Privacy Policy

*Last updated: 11 November 2026*

This policy explains how BlueTeam OÜ uses personal data when you contact
us, become our client, or visit this website.

### 1. Who we are

The controller of your personal data is **BlueTeam OÜ**, registry code
14454093, Narva mnt 5, 10117 Tallinn, Estonia, `info@blueteam.ee`.

Questions about your data go to our data protection contact,
Andrea Benetton, at `info@blueteam.ee`. We have not
appointed a data protection officer, because the law does not require
one for our activities.

### 2. What we use, why, and for how long

| When | Personal data | Why | Legal basis | How long |
|---|---|---|---|---|
| You contact us | name, email, phone, company, job title, your message | to answer you, and to prepare an offer if you ask for one | our legitimate interest in answering (Art. 6(1)(f)); steps before a contract at your request (Art. 6(1)(b)) | 24 months after our last exchange, unless it leads to a contract |
| You or your company become our client | the above, plus business address, tax number, signature, the contract and our correspondence | to make and perform the contract | contract (Art. 6(1)(b)); for a company client, our legitimate interest in dealing with its representatives (Art. 6(1)(f)) | the contract's life, then until claims under it are time-barred: 3 years after it ends |
| We invoice and get paid | invoices, payment details | accounting and tax | legal obligation (Art. 6(1)(c)), under the Estonian Accounting Act | 7 years from the end of the financial year in which we recorded the invoice |
| You visit this website | IP address, time, page requested, browser, in our host's server logs | to keep the site secure and working | our legitimate interest in security (Art. 6(1)(f)) | at most 90 days |

We use no cookies and no analytics or tracking on this website.

**Work in a client's systems.** When we work in a client's systems, we may see
personal data held there, such as logs, screenshots or settings. We
process it only on that client's behalf and on its instructions, under
our agreement with the client. The client's own privacy notice applies
to that data, not this one.

### 3. Whether you have to give us your data

Nothing obliges you to contact us. To make and perform a contract we
need the contact and billing details in the table above, and the law
requires them on our invoices. Without them we cannot work with you.

### 4. Who receives your data

We share personal data with the following providers. They work on
our behalf and on our instructions, unless the table says otherwise.

| Provider | What for | Where |
|---|---|---|
| Proton AG | email | Switzerland |
| 1984 ehf | website hosting | Iceland |
| Smart Accounts OÜ | accounting software | Estonia |
| Wisor Accounts OÜ | accounting and payroll services | Estonia |
| Holvi Payment Services Oy | payments; Holvi acts as an independent controller under its own [privacy policy] | Finland |
| OpenAI Ireland Ltd (business subscription) | AI tools, see section 5 | Ireland; copies for abuse monitoring in the United States |

We also disclose data where the law, a court or an authority requires
it, and to our legal advisers where we need advice.

### 5. AI tools

We use AI tools from Anthropic and OpenAI in our work.

- **Anthropic (Claude).** We do not enter your personal data, or
  personal data we handle for our clients, into it. Where a task needs a
  log, a screenshot or a document that contains personal data, we remove
  the personal data first. Anthropic receives no personal data from us,
  and is not among the recipients in section 4.
- **OpenAI (business subscription).** OpenAI processes what we enter on our
  instructions, under a data processing agreement, and does not use it
  to train its models. It may
  keep a copy for abuse monitoring in the United States (section 6).

Personal data we handle for a client goes into OpenAI's tools only where
that client has agreed to it in writing.

We make no decisions about you by automated means, and we do not
profile you.

### 6. Transfers outside the EEA

Our providers keep your data in the EEA or in Switzerland, with one
exception: OpenAI's copy for abuse monitoring in the United States
(sections 4 and 5). That copy is covered by Standard Contractual Clauses
adopted by the European Commission, and you can ask us for a copy of
these clauses at `info@blueteam.ee`. Under EU law, Switzerland is
covered by an adequacy decision of the European Commission. We do not
transfer your data to any other country. What Swiss law says about
these transfers is in section 10.

### 7. Social media

We have a page on LinkedIn. LinkedIn and we are joint controllers of the
statistics LinkedIn gives us about visits to our page. LinkedIn publishes
the essence of that arrangement [link: LinkedIn's Page Insights Joint
Controller Addendum], and you can exercise your rights against either of
us. Anything else you send us through LinkedIn or Telegram is also
processed by those platforms under their own privacy policies.

### 8. Your rights

You can ask us to:

- give you a copy of your data (the first copy is free);
- correct it, or complete it;
- erase it, or restrict how we use it, where the law allows;
- give it to you, or to another organisation, in a machine-readable form,
  where we use it under a contract or your consent.

Where we rely on consent, you can withdraw it at any time; that does not
affect what we did before you withdrew it.

We answer within one month. For complex or numerous requests we may take
two more months, and if so we tell you within the first month. If you
are in Switzerland, section 10 says what Swiss law adds to this.

> **Your right to object.** Where we use your data on the basis of our
> legitimate interests (section 2), you can object at any time, for
> reasons that concern your particular situation. We then stop, unless we
> show compelling legitimate grounds that override your interests, or we
> need the data for a legal claim. Write to `info@blueteam.ee`.

### 9. Complaints

You can complain to the Estonian Data Protection Inspectorate
(Andmekaitse Inspektsioon), Tatari 39, 10134 Tallinn, `info@aki.ee`,
or to the supervisory authority where you live or work in the EEA.

### 10. If you are in Switzerland

Where the Swiss Federal Act on Data Protection applies to our use of
your data, the following also applies:

- Switzerland's Federal Council recognises Estonia, Finland, Iceland
  and Ireland as countries with adequate data protection.
- We answer a request for a copy of your data within 30 days, free of
  charge. If we need longer, we tell you within those 30 days and say
  when you will have it. We may ask you to share the cost, up to
  CHF 300, only where answering takes disproportionate effort, and we
  tell you the amount before we start.

### 11. Changes

We may update this policy. The date at the top shows the current
version. Where a change affects how we use data you have already given
us, we tell you before it takes effect.

---

## Removed from the current page, and why

- The paragraph claiming the record-of-processing exemption
  (Article 30(5)): the exemption is unlikely to apply, and a notice is
  not the place for it.
- The data breach section: it promised more than Articles 33(1) and
  34(1) require, and Article 13 does not ask for it.
- "We do not collect any data from your visit": the host keeps server
  logs (now in section 2).
- "At your own risk" for social media: it does not discharge the joint
  controllership (now section 7).
- The glossary: it is not required, and its "privacy by default" entry
  was wrong. It can come back, corrected, if brand-comms wants it.
