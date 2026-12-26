# Seller check

An ad platform lists its publishers in `sellers.json`. Each publisher should name the same account ID in its own `ads.txt` or `app-ads.txt`. This compares the two, then runs an AI agent beside the rules in shadow mode: it investigates each account, a guard checks its answer, and nothing is changed or sent.

It uses iion's public files, read on 25 December 2026. I have no connection to iion.

## What the files show

iion lists 276 accounts as publishers. I could read the files of 110 of them.

| Publisher's own file | Accounts |
|---|---|
| Authorises the ID iion lists | 75 |
| Has no DIRECT line for iion | 30 |
| Authorises an ID that is not in iion's list | 3 |
| Authorises an ID that belongs to another company | 2 |
| Could not be read, so not judged | 166 |

The clearest cases:

- **Three publishers authorise an ID iion doesn't list.** preventivevet.com has 12093 (listed: 10282), blacklove.com has 12097 (listed: 10284) and follow.it has 12076 (listed: 10286).
- **Those three sit in a run of six accounts, 10281 to 10286, and none of the six is authorised.** The other three name only the reseller Adklip (10290).
- **Account 10174 is not in the list**, but three publishers name it as a reseller: cricheroes.com, oneindia.com and oziontech.com.
- **ID 10110 appears twice**, for landlordgame.com and landlord-go.com. Both belong to one company, so this may be deliberate.
- **Amazon (10209) and Big Cake (10329) are listed as publishers**, but 12 and 24 other domains name them as resellers. Under the IAB definition, a PUBLISHER account sells only what it owns.

The [IAB specification](https://github.com/InteractiveAdvertisingBureau/Supply-Chain-Validation/blob/main/sellers-json.md) says the list must include all sellers and that `seller_id` is the ID used in ads.txt.

## The agent in shadow mode

The agent has two tools, `read_lines` and `find_account`, and instructions in [SKILL.md](sellercheck/SKILL.md). It runs on a local 4B model. I ran it on the 110 accounts the rules could judge and 20 they could not.

| | Accounts |
|---|---|
| Same verdict as the rules | 124 of 130 |
| Different verdict, held by the guard | 6 of 6 |
| Same verdict, held by mistake | 0 of 124 |

The six misses were all accounts with no DIRECT line. In three of them the agent wrote that the file "contains a DIRECT line for ID 10290" when the line said RESELLER. The guard held them because the ID it cited wasn't on any DIRECT line the agent had read. Accounts took a median of 19 seconds each on a 4 GB laptop GPU.

The guard holds an answer that names an ID no tool returned, skips a lookup, or contradicts the lines the agent read. It uses the agent's trace, not the rules' verdict. The suggested ads.txt line is written by code, so the model can't get an ID wrong in it. Every tool call is in `data/shadow.json`.

**What I'd conclude:** for this check, use the rules. They are exact and instant. The agent is worth its cost only where the evidence is unstructured, such as a publisher's email reply or finding the domain where an app's file really lives. The shadow run, trace and guard would carry over to those jobs.

## Limits

- 166 publishers are not judged. 136 of the 326 listed domains, mostly game studios, are blocked by the network I used. The tool reports an unread file as unread, never as a missing line. Run it from an open network to fill these in.
- A missing line isn't always a mistake. The account may be inactive, or an app's file may be on another domain. iion would need to confirm each one.
- The rules are the answer key for the agent, so its score shows agreement with the rules, not independent accuracy. The guard checks the verdict and the IDs, not every word of the note.
- The code was written with help from an AI assistant.

## Run it

Needs Python 3.10+. No packages are needed except pytest for the tests. The agent needs Ollama.

```
python -m pytest
python -m sellercheck data/snapshot.json                          # report from the saved files
python -m sellercheck.fetch iion.io data/snapshot.json            # read the live files again
python -m sellercheck.shadow data/snapshot.json data/shadow.json  # run the agent
```

The model is a community Qwen3.5 4B fine-tune, [mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF](https://huggingface.co/mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF) at Q4_K_M, under the local name `heretic4b`. Set `SELLERCHECK_MODEL` to use another.
