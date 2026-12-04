**English** | [Español](../es/modo-equipo.md)

# Team mode: Beacon Hub and Beacon Local

Beacon has two parts:

| | Beacon Hub (cloud) | Beacon Local (machine or the organization's server) |
|---|---|---|
| What it does | Accounts, organization, Scrum roles per project, license and free trial, installations, audit trail, GitHub, Jira and Slack, public site and customer portal | Indexes the code, answers questions with sources and generates the documentation with local models |
| What it stores | Metadata only: people, roles, project names, audit events and the organization's GitHub, Jira and Slack tokens | The code, the index and the documentation |

The code is analyzed and the questions are answered in Beacon Local. Besides the metadata, only the text that a person
shares in Slack or in an issue goes through the Hub, and it could include parts of the code. In addition, an editor
connected through MCP receives the answers and the references to the code, and can send them to its own model. Beacon
Local verifies the session and the license with the Hub's public key on every request, without calling it. Without a
Hub configured, Beacon works on its own (standalone mode), as before.

## Roles

Roles work like tags, as in Discord: a person may hold several in the same project and their permissions add up. For example, a tech lead who also codes has the Tech lead and Developer tags. They are assigned by the organization's administrator, who contracts the seats. There are Scrum roles and roles for the rest of the company, who use Beacon without changing their tools.

| Role | Can |
|---|---|
| Developer | Ask the code, read the documentation, see their issues and the team's activity, use "Where do I start?", the implementation plan, "What should we test?" and the impact radius |
| QA | Same as a developer; their main tool is "What should we test?" |
| Support, Product and Observer | Ask and read the documentation; answers come in plain language, without code (if the model writes code, the server removes it), with the reference files at the end |
| Security | Ask, see the project's audit trail and the Overview |
| Tech lead | What a developer can, plus correct and verify documentation and answers, and see the Overview |
| Scrum Master | What a developer can, plus sync the project, see its audit trail and the Overview |
| Product Owner | What the Scrum Master can, and link the GitHub repository and the Jira project |
| Organization administrator | Everything: people, role tags, projects, plan, model server, disk space, and deleting projects |

## License and trial

Creating the organization starts a 30-day trial with every feature. After that, paid seats are
contracted per month, and their number decides the plan. Each seat costs the price of its band: $15,000 (CLP) for the
first 10, $12,000 from 11 to 40 and $9,000 from 41 to 200 (plus VAT), so the total never drops as people are added.
Administrators and anyone with at least one role that works with code take a seat. People who are only Support,
Product or Observer are free and cannot use the code tools, a rule the server enforces. The license is signed by the Hub; if it expires, Beacon Local blocks queries and documentation until it is
renewed (the customer portal stays available to the administrator). In the prototype the payment is simulated and recorded
in the audit trail.

### Sessions and Hub outages

Each session lasts 15 minutes and the interface renews it with the Hub while it is open. If Beacon Local cannot reach
the Hub, it accepts the sessions the Hub already signed for up to 8 more hours and the interface shows "No connection
to Beacon Hub": the team keeps asking and reading the documentation. Signing in, changing tags, issues, Slack and
verification need the Hub and come back when it answers; at that point, anyone who was removed can no longer get in.
After 5 failed sign-ins with the same email, the Hub locks it for 5 minutes and records it in the audit trail.

## Board: Kanban, sprint backlog and product backlog

The Board page shows the team's work read from Jira or GitHub, without moving it: Beacon does not change the status of
issues nor edit the backlog, and the team keeps working in its own tool.

- **Jira:** with a Scrum board, the active sprint (name, goal and days left), its issues in three columns (To do, In
  progress and Done, from the status category) and the board's backlog as the product backlog. With a Kanban board,
  the unfinished cards and those finished in the last two weeks.
- **GitHub:** the open milestone that ends first is the sprint, and open issues without a milestone are the product
  backlog. A closed issue is done; a label such as "in progress", "en curso" or "review" puts it in progress. Without
  milestones, the board shows the open issues.
- **Slack:** the Product Owner, the Scrum Master or the tech lead can post the sprint's progress to the team's channel
  (columns, percentage done, days left and issues in progress). Each post is recorded in the audit trail.

## "My work" and "Where do I start?"

With the project's GitHub repository linked, the My work page shows the issues assigned to the person (or all open
ones) and the team's latest commits, with their author and the issues they mention. The "Where do I start?" button
takes an issue's title and description and asks the code which files and functions to review first; the answer
cites its sources like any other.

The "Daily stand-up draft" button writes the person's stand-up in three sections (yesterday, today and blockers) from
their commits since the last working day (Friday on Mondays), local and on GitHub, and their open issues; it adds no
work that does not appear in that data and can be copied or shared on Slack.

To see "my issues", each person enters their GitHub username (in My work or in Team › Your GitHub and Jira accounts). Without a GitHub token
for the organization, the Hub only reads public repositories, within GitHub's rate limit.

## Code you follow

Each chat source has a "Follow file" button. When a tech lead verifies an answer or a document, they automatically
follow its files. When someone changes a file you follow, My work shows the commits that changed it since you last
looked, with their author and date; "Seen" marks them as reviewed and "Unfollow" removes it. Changes are counted from
the last commit seen for each file, so commits that arrive with a sync appear even if they were written earlier. In
a personal installation, the notice appears in the chat.

## Answer ratings

Below each chat answer, anyone can mark whether it was useful. A thumbs down optionally asks what is wrong or missing.
Ratings are stored in Beacon Local without the name of who voted and reach the tech lead in Overview > Ratings: "To
correct" (thumbs down, with the comments) and "Useful: candidates to verify" (thumbs up), sorted by number of votes.
When an answer is corrected and verified, or verified as it is, Beacon offers it first to whoever asks something
similar and closes the open ratings on that question; a rating can also be dismissed. Each Beacon Local keeps its
own, so the queue gathers those of the people using the same server.

## Team knowledge

What the team verifies or decides accumulates, and Beacon uses it when answering:

- **Context for the AI.** Besides the code, the model receives the verified answers similar to the question, the
  verified documentation of the files found and the team's decisions about those files. Below the answer, "Used the
  team's knowledge" says what it received. If the code contradicts it, the code wins. Not used for plain-language answers.
- **Currency.** After a commit is synced, every verified answer whose cited code changed is no longer offered and goes
  back to Overview > Ratings with the reason; a verified document becomes pending when the AI writes a new draft. If the
  tech lead dismisses it, it is not asked again.
- **Decisions.** In Overview > Decisions, whoever works with code records what was decided, why, the link to the issue
  or pull request and the files or folders it affects. Only whoever verifies can remove them.
- **How it grows.** Overview > Verified answers shows current answers, times reused, verified documents, decisions, what
  is pending because of code changes, the tech lead's queue and the median review time.
- **Knowledge in one person.** Overview > Knowledge flags the modules that only one person knows and have nothing verified.

## Team integrations

They are set up in the Hub's customer portal, under Integrations (administrator only); the credentials stay in the
Hub and never reach Beacon Local or the browsers. The administrator can send a test message to Slack.

| Tool | What it does in Beacon | What it needs |
|---|---|---|
| GitHub | The project's backlog (open issues, assigned to each person) and commit activity; commenting on an issue | A repository linked to the project; the organization's token (read, plus write on issues to comment) |
| Jira Cloud | The project's backlog from Jira (if the project has a Jira key, it is used instead of GitHub); commenting on an issue | Site `https://<site>.atlassian.net`, email and API token; the project key (for example, `BEAC`); each person enters their Jira email or accountId |
| Slack | Team notices (someone joined, a role changed, a project was added or synced, the plan was contracted) and "Share in Slack" for an answer | An incoming webhook (`https://hooks.slack.com/services/...`), which picks the channel |

From a "Where do I start?" answer you can **comment on the issue** (GitHub or Jira) or **share it in Slack**; both
ask for confirmation, because they send that tool the answer, which could include code, and its reference files; both are also
recorded in the audit trail. The Overview summary is shared in Slack with one click, without another confirmation. On
its own, Beacon only sends Slack the team notices, which carry no questions or code.

**Who knows these files.** Next to each answer, Beacon Local shows who changed the cited files the most, read from the
repository's git history (names and number of commits, no emails). It needs a clone with history; a copy without
history only shows whoever imported it.

**See someone else's work.** In My work, "See the work of…" shows the issues assigned to a project member and their
recent commits: useful to pick up their work, for example, if they went on vacation.

## Getting started

### With Docker Compose (Hub and Beacon on the same machine)

```bash
docker compose -f docker-compose.yml -f docker-compose.equipo.yml up -d --build
```

Open http://localhost:8000 and choose "Create organization". Then, in the customer portal (http://localhost:8100/portal.html),
add the projects with their repositories under Projects and roles.

### Without Docker

```bash
beacon-hub --port 8100 --data hub-data      # the Hub
```

In each Beacon Local's `config/config.yaml`:

```yaml
hub:
  url: http://hub-server:8100
```

The first time Beacon connects, it saves the Hub's public key (`public_key`) in that same section; from then on it does
not accept a different one unless it is changed by hand. It can also be set with the `BEACON_HUB_URL` and
`BEACON_HUB_PUBLIC_KEY` variables.

### Site and customer portal

At its own address the Hub also serves the public site (http://localhost:8100) and the customer portal
(http://localhost:8100/portal.html). On the site, the form creates the organization with the 30-day trial or contracts
a plan (simulated payment). In the portal, each person signs in with their Beacon account. There the administrator
manages the whole account, because the Hub is where it is validated: plan and seats, people and invitations (and
removing them), projects with their GitHub repository or Jira project, role tags, integrations, registered computers
(and revoking them) and the activity Beacon Local reports. It also sets the address of Beacon Local on their network
for the "Open Beacon" button. A Product Owner links the repository and Jira project of their projects there.

Beacon Local's Team page is read-only: it shows the plan, the projects with each person's role tags and the audit
trail, and lets each person enter their own GitHub and Jira accounts. For the administrator it has a "Manage in the
portal" button; inside Docker, the portal address the browser uses is set with `BEACON_HUB_PORTAL_URL`. The site files
come from the `site/` folder (or `BEACON_HUB_WEB`).

### Registering the computer

People are linked to the Hub when they sign in. In addition, the computer Beacon Local runs on is registered once: the
administrator uses "Register this computer" in Beacon Local's notice (each person can register their own as personal).
That computer then gets its own license even when nobody is signed in, shows up in the portal with its last contact
and version, and can be revoked by the administrator: on its next contact it wipes its indexes, documentation, clones
and credentials, and stops serving.

The computer's name has 2 to 60 characters and cannot repeat the name of another active computer in the organization,
ignoring case and extra spaces: the Hub answers that a computer with that name already exists and suggests adding the
place or the person. A revoked computer frees its name. The check and the registration run in one transaction, so two
simultaneous registrations with the same name cannot both succeed.

### Input limits

The Hub and Beacon Local validate every field and answer with one sentence in Spanish that names the field and its
limit. The interface shows those limits next to each field and, near the maximum, a character counter.

| Field | Limit |
|---|---|
| Organization, person or project name | 2 to 80 characters |
| Computer name | 2 to 60 characters, unique among active ones |
| Email | up to 254 characters; one pending invitation per email |
| Password | 8 to 128 characters |
| Project identifier | up to 64: letters, digits, ".", "_" or "-", starting with a letter or digit |
| Project name | unique in the organization (Hub) and in Beacon Local, which also rejects a repeated folder or repository URL |
| GitHub user | up to 39 characters: letters, digits and hyphens |
| Question | 3 to 4,000 characters |
| Rating comment | up to 500 characters |
| Technical decision | title 3 to 200, reason 3 to 4,000, up to 20 files or folders |
| Seats | 1 to 200; more is quoted |

### Almenara's panel (the provider)

At `/operador.html`, the Hub shows the company that sells Beacon its customers: how many pay and how many are on trial,
monthly revenue, the month's result against fixed costs, the break-even point and, per customer, its plan, seats,
expiry, computers online and version, and how many actions Beacon Local reported that week. It never shows code,
questions or the customer team's emails. Operator accounts are separate from customer accounts and are created with
`beacon-hub operador --email <email> --name <name>`.

## Audit trail

The Hub records who did what and when: sign-ins, invitations, roles, projects, plan, and from Beacon Local the
queries, syncs, deletions and model server changes. Neither the question text nor the code is stored. The
administrator sees the whole organization; the Product Owner and the Scrum Master, their projects.
