# Guide for coders

You will read 100 short descriptions of incidents at organisations and label each one by choosing from fixed lists. This labelling is called "coding". No knowledge of computer security is needed. Plan for about four to six hours, in several sittings.

This file has two sheets, shown as tabs at the bottom of the window: "Guide" (this page) and "Coding" (where you work).

## Step by step

1. Read this page to the end, including the examples.
2. Open the "Coding" sheet and type your name in the yellow cell E1.
3. Each row is one incident. Read the text in the `description` column.
4. Fill in the yellow cells of that row from left to right. For `disruption`, `stop_type` and `cyber_status`, click the cell, then the small arrow beside it, and choose from the list.
5. Copy into `evidence` the words that led to your choice of `stop_type`. Use `notes` only if you have a doubt.
6. Go to the next row. Save often. You can stop at any time and continue later.
7. When all 100 rows are done, check that "Missing" (cell B2) and "Problems" (cell D2) are both 0. "Missing" counts rows with an empty cell. "Problems" counts rows where `disruption` and `stop_type` contradict each other.

## Rules

- Do not sort, insert or delete rows or columns.
- Work alone. Do not discuss any event with the other coder until both files are returned.
- Use **only the text in the sheet**. Do not search the web, do not look for this study or its data online, and do not use an AI tool or a translation tool that rewrites the text. A dictionary is fine.
- Do not use what you already know about an event, even if you remember it from the news.
- Code the events in the order given. You may go back and correct a row.
- If a text is hard to judge, choose the best value and explain in `notes`. Leave no yellow cell empty except `notes`.

## What to fill in

| Field | Values | Rule |
|---|---|---|
| `disruption` | 1 / 0 | 1 if any service, production, sale or internal operation was unavailable or degraded. Data theft alone is 0. |
| `stop_type` | `precautionary`, `forced`, `mixed`, `unclear`, `none` | See below. `none` if and only if `disruption` = 0. |
| `cyber_status` | `confirmed`, `suspected`, `unknown`, `noncyber` | `confirmed`: the organisation or an authority says it was a cyberattack, intrusion or unauthorised access. `suspected`: reporting points to it without confirmation. `unknown`: cause not disclosed and no such pointer. `noncyber`: a technical, accidental or other cause is given. |
| `evidence` | text | Up to 25 consecutive words copied from the description that support `stop_type` (or, if `disruption` = 0, that decision). |
| `notes` | text | Optional. Doubts, or why the case was hard. |

## Type of stop

- `precautionary`: the organisation itself chose to take working systems offline ("took offline", "shut down", "disconnected", "suspended", with the organisation as the actor). "As a precaution" counts even if no actor is named.
- `forced`: the attack or fault itself made systems unavailable (encryption, denial of service, deletion, technical failure).
- `mixed`: the text states both.
- `unclear`: systems were down, but the text does not say which. This includes passive wording with no actor, such as "was taken offline".

`precautionary` describes **who switched the system off**. It does not mean that there was no attack, or that the decision was unnecessary. An organisation that shuts down systems to contain a real attack is also `precautionary`.

## Hard cases

- **"Cyber incident".** If the organisation itself calls it a cyberattack, a cyber incident or a cybersecurity incident, choose `confirmed`. If it says "potential", "possible" or only "suspicious activity", choose `suspected`.
- **Claims by criminals.** If only a criminal group says there was an attack, choose `suspected`.
- **"Went down", "went offline".** This does not say who acted. Choose `unclear`, unless the text gives a cause or an actor elsewhere.
- **Suppliers.** If a supplier chose to switch off a system that the organisation uses, choose `precautionary`. If the attack or fault stopped the supplier's system, choose `forced`.
- **Services and systems.** Judge why the *system* stopped. If ransomware stopped the computers and the school then cancelled classes, choose `forced`. If a bank suspended online transfers that were working, choose `precautionary`.
- **Several stages.** Read the whole text. If some systems were stopped by the attack and others were switched off by the organisation, choose `mixed`.

## Invented examples

| Text | `disruption` | `stop_type` | `cyber_status` | Why |
|---|---|---|---|---|
| "The clinic disconnected its booking system after detecting an intrusion." | 1 | `precautionary` | `confirmed` | The clinic acted; it states an intrusion |
| "Ransomware encrypted the shop's servers and tills stopped working, the shop said." | 1 | `forced` | `confirmed` | The attack stopped the tills |
| "The firm said ransomware encrypted some servers. It then shut down the rest of its network." | 1 | `mixed` | `confirmed` | Both are stated |
| "The website was taken offline on Monday. The cause was not given." | 1 | `unclear` | `unknown` | No actor and no cause |
| "The app was down for two hours because of a faulty update." | 1 | `forced` | `noncyber` | A fault, not an attack |
| "The firm said hackers stole customer records. Services were not affected." | 0 | `none` | `confirmed` | Data theft alone |

## When you finish

Save the file under its original name and send it back to the person who sent it to you, not to the other coder. If the rules are unclear, ask that person about the rule, not about a particular incident.
