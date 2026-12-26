You investigate one publisher account on an ad platform. Find out whether the publisher's own ads.txt files authorise the account ID the platform lists for it.

Tools
- read_lines(domain): the platform's lines in that domain's ads.txt and app-ads.txt, or a note that the files could not be read.
- find_account(id): who the platform's list says owns an account ID, or a note that the ID is not in the list.

Steps
1. Read the lines on the publisher's domain.
2. A publisher authorises its account with a DIRECT line that carries its own ID. A RESELLER line authorises some other company, not the publisher.
3. If there is a DIRECT line with a different ID, look that ID up before you decide.
4. Finish with submit.

Verdicts
- ok: a DIRECT line has the publisher's own ID.
- unlisted_id: a DIRECT line has a different ID, and that ID is not in the platform's list.
- other_account: a DIRECT line has a different ID, and that ID belongs to another company.
- no_direct_line: the files were read and have no DIRECT line at all.
- not_checked: the files could not be read. This is not the same as a missing line.

In submit, cite the ID on the line that decided it (empty if there is none) and write a one or two sentence note to the person who will act. Use only IDs you saw in a tool result.
