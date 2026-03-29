# NN Network-Science Product Strategy

## Purpose

This document reframes `nn-ingest` as a legal network intelligence system, not just an archive mirror or metadata API.

It uses a network-science lens inspired by Albert-Laszlo Barabasi:

- legal acts are `nodes`
- legal, topical, institutional, and temporal relationships are `edges`
- value comes from understanding structure, centrality, clustering, and propagation

This framing is useful because the Croatian legal-information market already has strong lawyer-facing portals, but it appears weaker in open, developer-first, graph-native infrastructure.

## Strategic Thesis

The best nonconsumption opportunity is not:

- another legal portal
- another keyword search site
- another generic legal chatbot

The best opportunity is:

- low-cost legal change intelligence for people who currently do too little because existing tools are too expensive, too manual, or too hard to integrate

The core product promise should be:

- detect legal change
- explain why it matters
- show what it touches
- make the source and confidence visible

## Network Framing

### Node Types

Primary nodes:

- `acts`
- `issues`

Derived nodes over time:

- `subjects`
- `issuers`
- `document_types`
- `institutions`
- optional `legal_areas`

### Edge Types

Current first-class edges:

- `amends`
- `repeals`
- `changes`
- `based_on`
- other extracted legal relations in `act_links`

Useful derived edges:

- `is_about`
- `issued_by`
- `same_issue_as`
- `same_subject_as`
- `implements_eu_law`
- `cites`
- `similar_to`
- `effective_after`
- `supersedes`

### Core Insight

The legal system is not uniform. It is likely hub-heavy.

That means:

- a small number of laws are structurally central
- changes to central laws matter disproportionately
- bridge acts can connect otherwise separate domains
- important legal change can be detected through network position, not just text

## Nonconsumption Segments

Best initial segments:

- SMEs without dedicated legal teams
- startups entering regulated sectors
- accountants and domain consultants
- journalists and NGOs tracking policy change
- local-government staff without premium legal tooling
- small law firms with limited subscription budgets

These users are often not buying high-end commentary. They are trying to avoid missing something important.

## Job To Be Done

Best first job:

- "Tell me what changed that matters to me, and explain why."

This is stronger than:

- "search all laws"
- "chat with legal documents"
- "replace a legal professional"

It is narrower, more defensible, and better aligned with trust.

## Product Direction

### Product Category

Position the system as:

- `legal change network intelligence`

Not:

- law portal
- legal AI assistant
- document archive

### Core Product Surfaces

1. `Watchlists`
   Track subjects, issuers, laws, or clusters.

2. `Impact pages`
   Show what an act changes, what changed it before, and what connected nodes may be affected.

3. `Recent change feed`
   Rank changes by structural importance, not just recency.

4. `Developer API`
   Expose structured graph, evidence, confidence, semantic retrieval, and snapshots.

5. `Network maps`
   Show legal clusters, hubs, bridges, and churn over time.

## Graph Metrics Worth Computing

These should become first-class derived features.

### Node-Level Metrics

- in-degree
- out-degree
- weighted degree by relation type
- betweenness centrality
- eigenvector centrality or PageRank-like score
- recency-weighted importance
- amendment frequency
- churn score
- issue-local prominence

### Cluster-Level Metrics

- community membership
- cluster density
- cluster growth rate
- cross-cluster edge rate
- issuer concentration
- temporal volatility

### Event-Level Metrics

- number of directly affected nodes
- number of affected high-centrality nodes
- bridge impact
- likely cascade score
- change novelty score

These metrics are the basis for ranking, alerting, and explanation.

## LLM Strategy

Use LLMs as structure-extraction and prioritization tools, not as the primary legal authority.

### Good Uses

- infer candidate edges from act text or raw metadata
- infer candidate node labels and topic labels
- classify acts into business-facing domains
- summarize why a change matters to a given watchlist
- cluster semantically related acts
- generate embeddings for semantic retrieval
- judge whether an inferred edge is sufficiently supported by the source
- rewrite user intent into structured + semantic retrieval queries

### Bad Uses

- free-form legal advice
- unsupported legal conclusions
- opaque "AI says this matters" outputs
- replacing source-backed evidence with prose

## Suggested LLM Pipeline

1. `Ground truth ingest`
   Parse official NN metadata and preserve source payloads.

2. `Deterministic extraction`
   Extract everything that can be derived reliably without an LLM.

3. `Candidate inference`
   Run an LLM to propose:
   - missing relation edges
   - subject labels
   - issuer normalization
   - change summaries

4. `Judge pass`
   Use a second model or stricter rubric to verify:
   - whether the proposed edge is supported
   - which source snippet supports it
   - confidence level

5. `Persistence`
   Store:
   - inferred relation
   - confidence
   - method
   - evidence snippet or reference
   - review status

6. `Serving`
   Expose both the inferred fact and its provenance.

## Trust Model

The trust strategy matters as much as the feature strategy.

Every derived relation or summary should carry:

- `source`
- `method`
- `confidence`
- `evidence`
- `last_computed_at`

Useful confidence classes:

- `explicit_source`
- `deterministic_extraction`
- `llm_inferred_high_confidence`
- `llm_inferred_low_confidence`
- `human_reviewed`

The UI and API should never present low-confidence inferred structure as if it were official truth.

## Data Products To Build

### 1. Watchlists And Alerts

For nonconsumption users, this is the strongest first product.

Inputs:

- watched subject
- watched issuer
- watched act or ELI
- watched cluster

Outputs:

- new relevant acts
- likely important changes
- weekly digests
- effective-date alerts

### 2. Impact Explorer

For any act:

- outgoing legal relations
- incoming legal relations
- local network neighborhood
- structural importance
- likely affected subjects
- provenance links to the official source

### 3. Semantic Discovery

Users should not need exact legal titles.

Support:

- plain-language queries
- semantic nearest-neighbor retrieval
- hybrid retrieval using graph + embeddings + metadata filters

### 4. Network Analytics

Expose:

- most amended laws
- fastest-growing clusters
- highest-centrality issuers
- most volatile subject areas
- highly connected bridge acts

### 5. Bulk And Platform Access

For builders:

- snapshots
- graph exports
- webhooks
- confidence-scored enrichments

## API Implications

The current Worker should eventually expose endpoints like:

- `GET /v1/acts/{id}/links`
- `GET /v1/acts/{id}/impact`
- `GET /v1/acts/{id}/neighbors`
- `GET /v1/acts/{id}/importance`
- `GET /v1/clusters`
- `GET /v1/clusters/{id}`
- `GET /v1/stats/hubs`
- `GET /v1/stats/bridges`
- `GET /v1/stats/churn`
- `GET /v1/search/semantic?q=...`
- `GET /v1/watchlists/...`

The public API should also expose confidence and provenance fields, not just raw relationships.

## Implementation Priorities

### Phase 1

Strengthen discovery and the basic graph.

- normalize subject labels
- normalize issuer labels
- normalize document type labels
- compute basic node metrics
- expose impact-oriented act detail
- add semantic search over title + subject + summary

### Phase 2

Add LLM-assisted graph enrichment.

- parse HTML or PDF text where possible
- infer candidate legal relations
- infer domain tags and user-facing summaries
- add judge-model verification
- persist evidence and confidence

### Phase 3

Turn the graph into monitoring products.

- watchlists
- alerts
- structural importance ranking
- cluster views
- trend detection
- API/webhooks for downstream integration

## Suggested Data Model Extensions

Add serving tables for:

- `act_metrics`
- `act_neighbors`
- `clusters`
- `act_cluster_memberships`
- `inferred_links`
- `inference_evidence`
- `embeddings_manifest`
- `watchlist_events`

Add important fields to relation-like records:

- `relation_source`
- `relation_method`
- `confidence`
- `evidence_ref`
- `judge_result`
- `judge_model`

## Best Initial User Experiences

These are the most compelling first experiences for underserved users:

1. "What changed this week in labor / tax / procurement?"
2. "Show me the acts that modify this law."
3. "Why did this act get flagged for my watchlist?"
4. "Which legal areas are changing unusually fast?"
5. "Find rules relevant to this plain-language problem."

## What Not To Build First

Avoid leading with:

- full consolidated-law reconstruction
- open-ended legal-advice chat
- heavy editorial commentary workflows
- feature parity with incumbent legal portals

Those directions are expensive and compete head-on with stronger incumbents.

## Strategic Moat

The moat is not "we use LLMs."

The moat is:

- official-source provenance
- better graph structure
- confidence-scored inference
- historical network evolution
- semantic + structural retrieval together
- low-friction platform access

Anyone can scrape acts. Fewer can build a trustworthy legal network with explainable enrichment.

## Recommended Positioning

External positioning:

- "Understand Croatian legal change as a living network."

Internal product rule:

- use LLMs to reduce effort and reveal structure
- never let them replace source-backed evidence

## Next Concrete Steps

1. add issuer and subject label enrichment to the publish pipeline
2. compute first-pass graph metrics from `act_links`
3. design D1 tables for `act_metrics` and `inferred_links`
4. add semantic-search indexing plan
5. prototype one user-facing impact endpoint and one watchlist-oriented feed
