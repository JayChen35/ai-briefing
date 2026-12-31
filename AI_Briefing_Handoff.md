# AI Briefing handoff

This is a portable personal briefing for Jason. Follow frontier models, AI safety, and the tools technical builders are testing. Cover physical AI when there is a meaningful engineering result in robotics, CAD, simulation, or manufacturing. Aerospace belongs when it teaches something new about AI or engineering.

The briefing opens on a phone with short cards and puts technical lessons at the end. Both the sample and the daily Python renderer offer Catch-up and Front page. Catch-up varies the visual by story. Prefer a useful chart redrawn from a paper when the values, units, and comparison are clear. Use a timeline, a relevant supplied photo, or a labeled source tile for a descriptive story. Put important numerals inside a chart or diagram. Reserve a flowchart for sequences or comparisons that become easier to follow visually. The automatic editor allows at most one flowchart per issue. The deck reserves the same card, graphic and footer dimensions at each screen width. Source chips pair a publisher mark with a clear destination. The offline HTML uses local lettermarks and contains no scripts or remote assets.

## Start here

Unzip the starter, open a terminal in it, and run these commands with Python 3.12 or later. The fixture command is offline and needs no credentials.

~~~sh
python3 render_sample.py --output AI_Briefing_Sample.html
python3 render_sample.py --format instinct --output AI_Briefing_Instinct.txt
python3 render_sample.py --format alert-replay --output AI_Briefing_Alert_Test.txt
python3 briefing.py issue --fixture fixtures/rsi.json --day 2026-12-30 --archive demo
python3 -m unittest -v test_briefing.py test_automation.py
~~~

Open **AI_Briefing_Sample.html** for the curated five-story retrospective. **AI_Briefing_Instinct.txt** is the corresponding body for Gmail or a direct paste into Instinct. Open **demo/issues/2026-12-30/issue.html** for the inference-free output of the daily pipeline. The matching JSON is the canonical edition, and the small coverage JSON records what it teaches. The 30-day fixture intentionally includes a retrospective. A live run selects from a two-day window and excludes cards already published in the previous seven calendar days.

~~~sh
python3 briefing.py issue --archive local-archive
python3 briefing.py watch --archive local-archive
~~~

A local watch without send enabled writes candidates under **watch/candidates/**. The live watcher establishes a separate silent baseline per publisher and applies a stricter first-party flagship release gate before sending.

## What is in code

| File | Responsibility |
|---|---|
| **sources.json** | Feed URLs, curated reading links, repository list, source types, matching rules, and time zone. Sources under curated links are references for a human or a future search adapter. Sources under feeds and github are automatically polled. |
| **briefing.py** | Collection and normalization, topic and source limits, ranking, edition and alert deduplication, evidence linkage, validation, and local or private Cloud Storage archive. |
| **editor_prompt.txt** | Optional inference instructions for selecting stories, proposing source-supported flow diagrams, and writing specific lessons. |
| **reader.py** and **issue_template.html** | Both offline layouts, source-labeled graphics, original links, and the same expandable deep dives at the end. Bar charts use verified, curated values. |
| **render_sample.py** | Rebuilds the edited retrospective with factual diagrams and lessons. It has no model or web dependency. |
| **learning_history.py** and **concepts.json** | Compact publication history and recurring concept IDs. Editorial context is limited to the eight most recent relevant concepts within a 21-day lookback. |
| **fixtures/rsi.json** and **test_briefing.py** | Replay the sample and check parsing, source boundaries, coverage gaps, corrupt model data, and duplicate execution. |
| **Dockerfile**, **bootstrap-personal-gcp.sh** and **deploy-gcp.sh** | Container image, personal project resources, and opt-in Cloud Run/Scheduler setup. |
| **gmail_delivery.py** and **authorize_gmail.py** | Authorize the personal sender with Gmail’s send-only scope, check the sender identity, email the edition to your own Gmail, and durably record each attempt. |
| **release_watch.py** and **test_automation.py** | Narrow first-party release gate, alert replay protection, and delivery, coverage, and cadence tests. |

## Evidence in, edition out

1. Poll public RSS or Atom and a short list of GitHub repos. GitHub REST reads issues, release notes and a bounded number of comments. It keeps human owner, member, or collaborator participation and public releases. Individual PRs, issues, and maintainer threads stay in discovery. For a builder story to earn its own card, look for a substantive release or independent write-up. Open with what the project does, who uses it, and how the development changes their workflow. For GitHub’s separate Discussions tab, add a read-only GraphQL adapter only if you find enough activity there to justify a token.
2. Extract direct X status URLs already present in trusted feeds or repo material. Collapse Twitter and X aliases by post ID. Show them as conversation leads alongside the source that surfaced them. The collector needs no X credential because it indexes these links without fetching the full X timeline. For the pilot, the public benchmark discussion is paired with its independent benchmark page. Treat secondhand posts and screenshots as leads. Automated direct X search has separate paid API access.
3. Normalize URLs, strip tracking, collapse arXiv versions, and shortlist recent entries. Place predictable limits on a single topic or publisher. Record source outages so a quiet edition can be distinguished from degraded coverage. The starter handles exact IDs and canonical URLs. Cross-outlet semantic deduplication is future work and should never merge separate events based only on a similar headline.
4. Run the model once per daily edition when explicitly enabled and there is eligible evidence. The model sees bounded excerpts, IDs, concept keys, and compact relevant coverage notes. Each lesson must name a method or concept, give a concrete example and finish with a check to apply to the next result. Label invented examples as illustrative. A recurring concept needs a specific addition. The renderer resolves URLs from the collected data. It does not use model-generated links. Unknown or repeated IDs, invalid sections, and request failures fall back to a deterministic issue. The validator checks the structure and evidence references. Subtle factual errors still require editorial review.
5. Write a canonical JSON record and render the HTML from it. If the same day runs twice, reuse the winner. If a run gets interrupted after JSON is written, the next run reconstructs the HTML and coverage files. Cloud object creation uses a generation precondition and local output uses exclusive creation. Alert candidates use a separate unique key and never go through the model.

Useful starting reading beyond the scheduled feeds includes METR, UK AISI, Apollo, Redwood, Anthropic model releases, Google DeepMind, Physical Intelligence, and MIT DeCoDe. Keep reviewed names such as Simon Willison, Jack Clark, Nathan Lambert, and Latent Space in the registry. Add or remove feeds based on the stories they produce. Keep routine aerospace coverage low and favor primary or independently measured outcomes for the lead.

A pilot social lead is [the public X benchmark link](https://x.com/ArtificialAnlys/status/2135099265554997386), with the [Artificial Analysis result page](https://artificialanalysis.ai/models/claude-opus-5-6) as corroboration. Keep public X links in their own Conversation leads section and link the underlying measurements alongside them. [GitHub REST docs](https://docs.github.com/en/rest/issues/issues) · [GitHub Discussions GraphQL docs](https://docs.github.com/en/graphql/guides/using-the-graphql-api-for-discussions) · [X API pricing](https://docs.x.com/x-api/getting-started/pricing)

## Carry forward what the briefing already taught

Each edition writes **issues/YYYY-MM-DD/coverage.json** alongside its HTML. Each lesson adds a stable concept ID, title, and a takeaway capped at 140 characters. It also records the card IDs for existing story deduplication. A later run reads the previous 21 days, keeps the latest entry and count for each concept, and passes at most eight relevant entries to the optional editor. Earlier issues with no structured lessons still contribute their card IDs over the established seven-day deduplication window.

For example, after an issue explains the 50% time horizon, a new evaluation can use the same concept ID and teach how an 80% reliability threshold changes the interpretation. The editor has to supply that new angle for a returning concept. The rendered lesson can show the earlier one-line takeaway and the addition as separate fields. History records publication. There is no tracker for whether you opened an issue or what you learned.

A full run starts with an empty history. To opt in to using the retrospective as previously covered material, pick the date you want it counted for and seed your local archive once.

~~~sh
python3 render_sample.py --seed-history local-archive --seen-day 2026-12-30
~~~

The sample marker occupies its own key and can share a day with a daily edition. The lookback is based on the edition date. It is a small editorial record, not a chat transcript. Runs without inference can still produce the two-layout issue and retain deduplication, but they do not generate new lessons from excerpts.

## Gmail and Instinct

The accepted File design uses a fixed-height Catch-up deck, mixed graphics, source chips, a plain-text logline, and an expandable deep dive. The sender delivers that exact plain-text packet in a message with subject **[AI Briefing] Catch-up — YYYY-MM-DD**. It sends from personal Gmail to the same personal Gmail. Update the test filter to match that personal **From** address and the **AI Briefing** subject. Apply the **AI Briefing** label, mark as read, and skip Inbox if that matches your preference. Include archived and read messages in Instinct’s search. Keep **AI Alert** outside that filter so alerts stay visible. [Gmail filter instructions](https://support.google.com/mail/answer/6579)

Ask Instinct once:

> Set up an unattended Gmail watch for my personal mailbox. When a new email from my own Gmail has a subject beginning “[AI Briefing] Catch-up —”, read its full body, including archived or read messages. Process each message only once. Create the private Catch-up File using its instructions and text me a one-line summary plus its private link. Separately, for a new message from that same sender beginning “[AI Alert]” with VERIFIED BREAKING in the body, text me the 🚨 headline in bold if supported and include the official source. If you support mail-arrival triggers, use them. Otherwise set up the most frequent recurring Gmail check your account supports. Keep quiet when there is no new match. Tell me which trigger or schedule you actually saved.

Manually reading a test message has worked. Confirm that Instinct can create and run this recurring watch in your account, then verify once with a fresh scheduled delivery. If its response only offers a reminder or a manual prompt, the Gmail jobs can still run and archive independently, but the automatic iMessage/File step needs a supported trigger. There is no Instinct webhook or account credential in this bundle.

## Personal setup and activation

Prerequisites are a personal Google account, a personal Google Cloud project linked to personal billing, and permission to make OAuth credentials there. Company resources and the previous hosted sample are independent. Keep the entire setup in a personal account. Cloud Scheduler and Cloud Run charges accrue to that billing account. Google charges a minimum billable duration for a Cloud Run job instance. [Create a project](https://docs.cloud.google.com/sdk/gcloud/reference/projects/create) · [Link billing](https://docs.cloud.google.com/sdk/gcloud/reference/billing/projects/link) · [Cloud Run pricing](https://cloud.google.com/run/pricing)

1. In the personal project, sign in to gcloud with the personal Gmail account. Unzip this bundle. Set PERSONAL_PROJECT and BRIEFING_GMAIL_ADDRESS, then run **bash bootstrap-personal-gcp.sh**. It checks the active account, rejects an organization-managed project, and prepares a private archive bucket, two service accounts, a Secret Manager slot, and an Artifact Registry. Copy the non-secret variables it prints into your deployment shell.
2. In Google Auth Platform, configure an External OAuth app for your own use and create a Desktop OAuth client. A test-mode external app can issue short-lived refresh tokens, so confirm the published consent configuration is suitable for recurring delivery before activation. The helper asks for send-only Gmail permission plus basic identity to verify which account authorized it. Run the helper on a computer with your browser and gcloud signed in. The localhost redirect needs to reach that computer. Install **google-auth-oauthlib** into the Python environment first. [Desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) · [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Refresh token rules](https://developers.google.com/identity/protocols/oauth2)

~~~sh
python3 -m pip install google-auth-oauthlib
python3 authorize_gmail.py /path/to/desktop-client.json --project "$PERSONAL_PROJECT" --gmail "$BRIEFING_GMAIL_ADDRESS"
~~~

The helper writes directly to Secret Manager. The browser displays the Google consent request and the helper checks the selected sender against the expected personal address. Keep the desktop OAuth client file on your own computer and out of the build directory. The build context also excludes arbitrary files. Do not paste tokens or OAuth client credentials into a chat or repo.

3. Build and push the container to the project’s Artifact Registry. For a local Docker installation, configure gcloud’s Docker credential helper for the regional registry, build from this directory and push. Cloud Build is an alternative if its build identity has Artifact Registry write access.

~~~sh
export IMAGE="$RUN_REGION-docker.pkg.dev/$PERSONAL_PROJECT/briefing/briefing:v1"
gcloud auth configure-docker "$RUN_REGION-docker.pkg.dev"
docker build -t "$IMAGE" .
docker push "$IMAGE"
~~~

4. Choose BRIEFING_FIRST_DAY as the first local issue date. Noon Pacific is the default. Set BRIEFING_GMAIL_SECRET to the secret reference with a numbered version, such as **briefing-gmail-auth:1**. Use **bash deploy-gcp.sh --deploy-jobs** to create the jobs without scheduling them. To use model-assisted editing and deeper analysis, set BRIEFING_MODEL and MODEL_KEY_SECRET. Grant the runtime account access to that one Secret Manager secret. The deterministic edition remains available when inference is off or fails.

~~~sh
export BRIEFING_FIRST_DAY="YYYY-MM-DD"
export BRIEFING_GMAIL_SECRET="briefing-gmail-auth:1"
bash deploy-gcp.sh --deploy-jobs
bash deploy-gcp.sh --enable-schedules
~~~

The activation command checks that the deployed credential resolves to your personal Gmail, starts the release watcher to establish its quiet baseline, and only then creates schedules. The issue job wakes at noon daily and does nothing on alternate local dates. The anchor date keeps the schedule correct across month boundaries. A second job checks releases every 30 minutes. The first pass suppresses existing headlines.

Start with the two configured first-party publishers, OpenAI and Anthropic. An alert automatically sends only for a fresh flagship launch that matches the allowlisted first-party host and launch title. Preview, minor variants, pricing or workflow announcements, commentary, and historical items stay quiet. The watcher validates Anthropic headlines on the linked article and uses its published date. It watches the official OpenAI RSS feed. Confirm both feeds on the initial run. No model controls the alert gate.

## What survives across days

Both Cloud Run jobs use the same private bucket. An issue writes its canonical JSON and the exact Instinct-ready email body. Successful Gmail delivery records a provider message ID and writes the coverage snapshot. Earlier editions contribute seven calendar days of story deduplication and a 21-day concept history. An issue that failed delivery does not populate email coverage history. The first project starts with an empty history unless you explicitly seed the accepted retrospective. To seed a cloud bucket, use the local sample seed command above and copy **coverage/sample.json** into the same key in the private bucket.

The issue date and normalized flagship release each have an independent delivery key. Storage claims are conditional and creation-only. A later execution with a Gmail receipt skips the send. If a send times out after dispatch, the claim remains visible and automatic retries stop for that item. Inspect your personal Sent folder, the Cloud Run log, and the **deliveries/** record before clearing a claim. This avoids repeat sends when Gmail may already have accepted a message.

The wiring was tested locally with mocked Gmail and saved evidence. A personal project, Gmail consent, first real job execution, and Instinct’s unattended trigger must each be verified before the full chain can be called live.

## Next-agent acceptance checks

- Rebuild the fixture twice in the same archive and compare artifact bytes. Reuse the first successful issue.
- Verify that a repo user with no maintainer evidence does not get a maintainer label. Verify that an X-only lead cannot become an alert.
- Force a feed failure and a model response with a bogus ID. A partial feed failure should show a coverage gap. A failed editorial response should produce deterministic cards.
- Check both offline layouts in a phone browser, including swiping, source labels, and expanders. Use the curated sample to evaluate diagrams and technical lessons without invoking a model. Test a returning topic after seven days and verify the editor sees the prior takeaway and must supply a new one.
- Before sending production mail, verify the sender, use two distinct test subjects, verify the Gmail filter, and confirm unsolicited Instinct notification separately.
