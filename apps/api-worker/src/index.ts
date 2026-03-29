export interface Env {
  DB: D1Database;
  RAW_BUCKET?: R2Bucket;
}

type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue };

function json(data: JsonValue, init?: ResponseInit): Response {
  const headers = new Headers(init?.headers);
  headers.set("content-type", "application/json; charset=utf-8");
  return new Response(JSON.stringify(data), {
    ...init,
    headers,
  });
}

function html(content: string, init?: ResponseInit): Response {
  const headers = new Headers(init?.headers);
  headers.set("content-type", "text/html; charset=utf-8");
  return new Response(content, {
    ...init,
    headers,
  });
}

function badRequest(message: string): Response {
  return json({ error: { code: "bad_request", message } }, { status: 400 });
}

function notFound(message: string): Response {
  return json({ error: { code: "not_found", message } }, { status: 404 });
}

function parsePositiveInt(value: string | null, fallback: number): number {
  if (value === null || value === "") {
    return fallback;
  }
  const parsed = Number.parseInt(value, 10);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

function buildOpenApi(origin: string): JsonValue {
  const examples = {
    part: "SL",
    year: 2026,
    issueNumber: 32,
    actNumber: "388",
    subjectSlug: "nn_legal_area-28",
  };

  return {
    openapi: "3.1.0",
    info: {
      title: "NN API",
      version: "0.1.0",
      description:
        "Read-only API for NN issues, acts, relations, and extracted subject metadata served from Cloudflare Worker + D1.",
    },
    servers: [{ url: origin }],
    tags: [
      { name: "Meta", description: "Service metadata and status endpoints." },
      { name: "Issues", description: "Issue list and issue detail endpoints." },
      { name: "Acts", description: "Act search and act detail endpoints." },
      { name: "Subjects", description: "Derived subject facets extracted from raw JSON-LD." },
    ],
    paths: {
      "/v1/health": {
        get: {
          tags: ["Meta"],
          summary: "Health check",
          operationId: "getHealth",
          description: "Use this as the simplest liveness probe for the Worker.",
          responses: {
            "200": {
              description: "Worker health response.",
              content: {
                "application/json": {
                  example: {
                    ok: true,
                    service: "nn-api-worker",
                    version: "v1",
                  },
                },
              },
            },
          },
        },
      },
      "/v1/status": {
        get: {
          tags: ["Meta"],
          summary: "Latest publish snapshot",
          operationId: "getStatus",
          description: "Shows the latest published snapshot and row counts currently loaded into D1.",
          responses: {
            "200": {
              description: "Latest published snapshot and row counts.",
              content: {
                "application/json": {
                  example: {
                    ok: true,
                    snapshot: {
                      snapshot_id: "20260329T121722Z",
                      published_at: "2026-03-29T12:17:25.783056+00:00",
                      source_db_hash: "b5bbbe332e831e68449182c2f01aebd4307239a0869a15f6b396aa5c9eb03bdb",
                      acts_count: 91501,
                      links_count: 37183,
                      issues_count: 4807,
                    },
                  },
                },
              },
            },
          },
        },
      },
      "/v1/issues": {
        get: {
          tags: ["Issues"],
          summary: "List issues",
          operationId: "listIssues",
          description: "Good starting point for discovery. Try `part=SL&year=2026&limit=3`.",
          parameters: [
            {
              in: "query",
              name: "part",
              schema: { type: "string" },
              description: "Issue part code such as SL.",
              example: examples.part,
            },
            {
              in: "query",
              name: "year",
              schema: { type: "integer" },
              description: "Issue publication year.",
              example: examples.year,
            },
            {
              in: "query",
              name: "status",
              schema: { type: "string" },
              description: "Issue ingest status.",
              example: "complete",
            },
            {
              in: "query",
              name: "limit",
              schema: { type: "integer", minimum: 1, maximum: 100, default: 20 },
              description: "Maximum number of issues returned.",
              example: 3,
            },
          ],
          responses: {
            "200": {
              description: "Issue list.",
              content: {
                "application/json": {
                  example: {
                    items: [
                      {
                        part: "SL",
                        year: 2026,
                        issue_number: 32,
                        act_count: 12,
                        status: "complete",
                        issue_r2_key: "raw/sl/2026/issue-32/issue.json",
                      },
                    ],
                    next_cursor: null,
                  },
                },
              },
            },
          },
        },
      },
      "/v1/issues/{part}/{year}/{issueNumber}": {
        get: {
          tags: ["Issues"],
          summary: "Get issue detail",
          operationId: "getIssue",
          description: "Known-good example: `/v1/issues/SL/2026/32`.",
          parameters: [
            {
              in: "path",
              name: "part",
              required: true,
              schema: { type: "string" },
              example: examples.part,
            },
            {
              in: "path",
              name: "year",
              required: true,
              schema: { type: "integer" },
              example: examples.year,
            },
            {
              in: "path",
              name: "issueNumber",
              required: true,
              schema: { type: "integer" },
              example: examples.issueNumber,
            },
          ],
          responses: {
            "200": {
              description: "Issue detail with act numbers.",
              content: {
                "application/json": {
                  example: {
                    part: "SL",
                    year: 2026,
                    issue_number: 32,
                    act_numbers: ["388", "387", "379"],
                    act_count: 12,
                    status: "complete",
                    issue_r2_key: "raw/sl/2026/issue-32/issue.json",
                  },
                },
              },
            },
            "404": {
              description: "Issue not found.",
            },
          },
        },
      },
      "/v1/issues/{part}/{year}/{issueNumber}/acts": {
        get: {
          tags: ["Issues"],
          summary: "List acts in an issue",
          operationId: "listIssueActs",
          description: "Known-good example: `/v1/issues/SL/2026/32/acts`.",
          parameters: [
            {
              in: "path",
              name: "part",
              required: true,
              schema: { type: "string" },
              example: examples.part,
            },
            {
              in: "path",
              name: "year",
              required: true,
              schema: { type: "integer" },
              example: examples.year,
            },
            {
              in: "path",
              name: "issueNumber",
              required: true,
              schema: { type: "integer" },
              example: examples.issueNumber,
            },
          ],
          responses: {
            "200": {
              description: "Acts published in the issue.",
              content: {
                "application/json": {
                  example: {
                    issue: {
                      part: "SL",
                      year: 2026,
                      issue_number: 32,
                      act_numbers: ["388", "387", "379"],
                    },
                    items: [
                      {
                        part: "SL",
                        year: 2026,
                        issue_number: 32,
                        act_number: "388",
                        title: "Odluka Ustavnog suda Republike Hrvatske broj: U-IIIA-2277/2025 i dr. od 25. veljače 2026.",
                      },
                    ],
                  },
                },
              },
            },
            "404": {
              description: "Issue not found.",
            },
          },
        },
      },
      "/v1/acts": {
        get: {
          tags: ["Acts"],
          summary: "List acts",
          operationId: "listActs",
          description:
            "Use this for discovery before detail lookups. Good examples are `?limit=3`, `?part=SL&year=2026`, or `?subject=nn_legal_area-28&has_pdf=true`.",
          parameters: [
            {
              in: "query",
              name: "part",
              schema: { type: "string" },
              example: examples.part,
            },
            {
              in: "query",
              name: "year",
              schema: { type: "integer" },
              example: examples.year,
            },
            {
              in: "query",
              name: "q",
              schema: { type: "string" },
              description: "Case-insensitive title substring search.",
              example: "ustavni sud",
            },
            {
              in: "query",
              name: "subject",
              schema: { type: "string" },
              description: "Subject slug from /v1/subjects.",
              example: examples.subjectSlug,
            },
            {
              in: "query",
              name: "has_pdf",
              schema: { type: "boolean" },
              example: true,
            },
            {
              in: "query",
              name: "limit",
              schema: { type: "integer", minimum: 1, maximum: 100, default: 20 },
              example: 3,
            },
          ],
          responses: {
            "200": {
              description: "Act list.",
              content: {
                "application/json": {
                  example: {
                    items: [
                      {
                        part: "SL",
                        year: 2026,
                        issue_number: 32,
                        act_number: "388",
                        eli: "https://narodne-novine.nn.hr/eli/sluzbeni/2026/32/388",
                        title: "Odluka Ustavnog suda Republike Hrvatske broj: U-IIIA-2277/2025 i dr. od 25. veljače 2026.",
                        raw_r2_key: "raw/sl/2026/issue-32/acts/388.json",
                        has_pdf: 1,
                      },
                    ],
                    next_cursor: null,
                  },
                },
              },
            },
          },
        },
      },
      "/v1/acts/{part}/{year}/{issueNumber}/{actNumber}": {
        get: {
          tags: ["Acts"],
          summary: "Get act detail",
          operationId: "getAct",
          description: "Known-good example: `/v1/acts/SL/2026/32/388`.",
          parameters: [
            {
              in: "path",
              name: "part",
              required: true,
              schema: { type: "string" },
              example: examples.part,
            },
            {
              in: "path",
              name: "year",
              required: true,
              schema: { type: "integer" },
              example: examples.year,
            },
            {
              in: "path",
              name: "issueNumber",
              required: true,
              schema: { type: "integer" },
              example: examples.issueNumber,
            },
            {
              in: "path",
              name: "actNumber",
              required: true,
              schema: { type: "string" },
              example: examples.actNumber,
            },
          ],
          responses: {
            "200": {
              description: "Act detail.",
              content: {
                "application/json": {
                  example: {
                    part: "SL",
                    year: 2026,
                    issue_number: 32,
                    act_number: "388",
                    eli: "https://narodne-novine.nn.hr/eli/sluzbeni/2026/32/388",
                    title: "Odluka Ustavnog suda Republike Hrvatske broj: U-IIIA-2277/2025 i dr. od 25. veljače 2026.",
                    raw_r2_key: "raw/sl/2026/issue-32/acts/388.json",
                    has_pdf: 1,
                  },
                },
              },
            },
            "404": {
              description: "Act not found.",
            },
          },
        },
      },
      "/v1/subjects": {
        get: {
          tags: ["Subjects"],
          summary: "List subjects",
          operationId: "listSubjects",
          description:
            "This is the easiest place to find valid `subject` filter values for `/v1/acts`. Known-good example: `nn_legal_area-28`.",
          parameters: [
            {
              in: "query",
              name: "scheme",
              schema: { type: "string" },
              example: "nn_legal_area",
            },
            {
              in: "query",
              name: "limit",
              schema: { type: "integer", minimum: 1, maximum: 200, default: 50 },
              example: 5,
            },
          ],
          responses: {
            "200": {
              description: "Subject list ordered by act count.",
              content: {
                "application/json": {
                  example: {
                    items: [
                      {
                        subject_iri: "https://narodne-novine.nn.hr/eli/vocabularies/nn-legal-area/28",
                        scheme: "nn_legal_area",
                        label: null,
                        slug: "nn_legal_area-28",
                        act_count: 12697,
                      },
                    ],
                    next_cursor: null,
                  },
                },
              },
            },
          },
        },
      },
      "/v1/subjects/{slug}": {
        get: {
          tags: ["Subjects"],
          summary: "Get subject detail",
          operationId: "getSubject",
          description: "Known-good example: `/v1/subjects/nn_legal_area-28`.",
          parameters: [
            {
              in: "path",
              name: "slug",
              required: true,
              schema: { type: "string" },
              example: examples.subjectSlug,
            },
          ],
          responses: {
            "200": {
              description: "Subject detail.",
              content: {
                "application/json": {
                  example: {
                    subject_iri: "https://narodne-novine.nn.hr/eli/vocabularies/nn-legal-area/28",
                    scheme: "nn_legal_area",
                    label: null,
                    slug: "nn_legal_area-28",
                    act_count: 12697,
                  },
                },
              },
            },
            "404": {
              description: "Subject not found.",
            },
          },
        },
      },
      "/v1/subjects/{slug}/acts": {
        get: {
          tags: ["Subjects"],
          summary: "List acts for a subject",
          operationId: "listSubjectActs",
          description: "Known-good example: `/v1/subjects/nn_legal_area-28/acts`.",
          parameters: [
            {
              in: "path",
              name: "slug",
              required: true,
              schema: { type: "string" },
              example: examples.subjectSlug,
            },
          ],
          responses: {
            "200": {
              description: "Acts associated with the subject.",
              content: {
                "application/json": {
                  example: {
                    subject: {
                      slug: "nn_legal_area-28",
                      scheme: "nn_legal_area",
                    },
                    items: [
                      {
                        part: "SL",
                        year: 2026,
                        issue_number: 32,
                        act_number: "379",
                        title: "Uredba o izmjenama Uredbe o tijelima u sustavu upravljanja i kontrole za provedbu programa kojima se podržava cilj »Europska teritorijalna suradnja« u Republici Hrvatskoj u financijskom razdoblju 2021. - 2027.",
                      },
                    ],
                    next_cursor: null,
                  },
                },
              },
            },
            "404": {
              description: "Subject not found.",
            },
          },
        },
      },
      "/openapi.json": {
        get: {
          tags: ["Meta"],
          summary: "OpenAPI document",
          operationId: "getOpenApi",
          description: "Machine-readable OpenAPI 3.1 document that drives the Swagger UI on `/docs`.",
          responses: {
            "200": {
              description: "Machine-readable OpenAPI 3.1 document.",
            },
          },
        },
      },
      "/docs": {
        get: {
          tags: ["Meta"],
          summary: "Swagger UI",
          operationId: "getDocs",
          description: "Interactive docs with ready-to-run example values for the most useful routes.",
          responses: {
            "200": {
              description: "Interactive API documentation.",
            },
          },
        },
      },
    },
    components: {
      schemas: {
        Error: {
          type: "object",
          properties: {
            error: {
              type: "object",
              properties: {
                code: { type: "string" },
                message: { type: "string" },
              },
              required: ["code", "message"],
            },
          },
          required: ["error"],
        },
      },
    },
  };
}

function renderSwaggerHtml(specUrl: string): string {
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>NN API Docs</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css" />
    <style>
      body {
        margin: 0;
        background: #f3efe6;
        color: #1f2328;
        font-family: Georgia, "Times New Roman", serif;
      }
      header {
        padding: 20px 24px 12px;
        border-bottom: 1px solid #d8d0c1;
        background: linear-gradient(135deg, #f7f1e7 0%, #ece4d6 100%);
      }
      h1 {
        margin: 0;
        font-size: 28px;
      }
      p {
        margin: 8px 0 0;
        max-width: 760px;
        line-height: 1.45;
      }
      #swagger-ui {
        max-width: 1200px;
        margin: 0 auto;
      }
    </style>
  </head>
  <body>
    <header>
      <h1>NN API</h1>
      <p>Read-only documentation for the Cloudflare Worker API that serves issues, acts, and derived subject metadata from the NN archive snapshot.</p>
    </header>
    <div id="swagger-ui"></div>
    <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
      window.ui = SwaggerUIBundle({
        url: ${JSON.stringify(specUrl)},
        dom_id: "#swagger-ui",
        deepLinking: true,
        displayRequestDuration: true,
        docExpansion: "list",
        defaultModelsExpandDepth: 1
      });
    </script>
  </body>
</html>`;
}

async function handleIssueList(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  const filters: string[] = [];
  const bindings: unknown[] = [];

  const part = url.searchParams.get("part");
  if (part) {
    filters.push("part = ?");
    bindings.push(part.toUpperCase());
  }

  const year = url.searchParams.get("year");
  if (year) {
    filters.push("year = ?");
    bindings.push(Number.parseInt(year, 10));
  }

  const status = url.searchParams.get("status");
  if (status) {
    filters.push("status = ?");
    bindings.push(status);
  }

  const limit = Math.min(parsePositiveInt(url.searchParams.get("limit"), 20), 100);

  let sql = `
    SELECT
      part,
      year,
      issue_number,
      act_count,
      status,
      issue_r2_key,
      created_at,
      updated_at
    FROM issues
  `;

  if (filters.length > 0) {
    sql += ` WHERE ${filters.join(" AND ")}`;
  }

  sql += `
    ORDER BY year DESC, issue_number DESC
    LIMIT ?
  `;
  bindings.push(limit);

  const result = await env.DB.prepare(sql).bind(...bindings).all<Record<string, JsonValue>>();
  return json({
    items: result.results ?? [],
    next_cursor: null,
  });
}

async function handleIssueDetail(pathname: string, env: Env): Promise<Response> {
  const parts = pathname.split("/").filter(Boolean);
  if (parts.length !== 5 && parts.length !== 6) {
    return notFound("Issue route not found");
  }

  const [, , apiPart, yearValue, issueValue, tail] = parts;
  const year = Number.parseInt(yearValue, 10);
  const issueNumber = Number.parseInt(issueValue, 10);

  if (!Number.isFinite(year) || !Number.isFinite(issueNumber)) {
    return badRequest("Invalid issue identifier");
  }

  const issue = await env.DB.prepare(
    `
      SELECT
        part,
        year,
        issue_number,
        act_numbers_json,
        act_count,
        status,
        issue_path,
        issue_r2_key,
        created_at,
        updated_at
      FROM issues
      WHERE part = ? AND year = ? AND issue_number = ?
      LIMIT 1
    `,
  )
    .bind(apiPart.toUpperCase(), year, issueNumber)
    .first<Record<string, JsonValue>>();

  if (!issue) {
    return notFound("Issue not found");
  }

  if (tail === "acts") {
    const acts = await env.DB.prepare(
      `
        SELECT
          part,
          year,
          issue_number,
          act_number,
          position,
          eli,
          title,
          document_type_iri,
          passed_by_iri,
          publication_date,
          document_date,
          pdf_url,
          canonical_url,
          amendment_kind,
          resolved_target_eli,
          resolution_confidence,
          source_layer,
          raw_r2_key,
          has_pdf
        FROM acts
        WHERE part = ? AND year = ? AND issue_number = ?
        ORDER BY position ASC, act_number ASC
      `,
    )
      .bind(apiPart.toUpperCase(), year, issueNumber)
      .all<Record<string, JsonValue>>();

    return json({
      issue: {
        ...issue,
        act_numbers: JSON.parse(String(issue.act_numbers_json)),
      },
      items: acts.results ?? [],
    });
  }

  return json({
    ...issue,
    act_numbers: JSON.parse(String(issue.act_numbers_json)),
  });
}

async function handleStatus(env: Env): Promise<Response> {
  const snapshot = await env.DB.prepare(
    `
      SELECT snapshot_id, published_at, source_db_hash, acts_count, links_count, issues_count
      FROM publish_snapshots
      ORDER BY published_at DESC
      LIMIT 1
    `,
  ).first<Record<string, string | number | null>>();

  if (snapshot) {
    return json({
      ok: true,
      snapshot,
    });
  }

  const counts = await env.DB.prepare(
    `
      SELECT
        (SELECT COUNT(*) FROM issues) AS issues_total,
        (SELECT COUNT(*) FROM acts) AS acts_total,
        (SELECT COUNT(*) FROM act_links) AS links_total
    `,
  ).first<Record<string, number>>();

  return json({
    ok: true,
    snapshot: null,
    counts: counts ?? {
      issues_total: 0,
      acts_total: 0,
      links_total: 0,
    },
  });
}

async function handleActList(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  const filters: string[] = [];
  const bindings: unknown[] = [];

  const part = url.searchParams.get("part");
  if (part) {
    filters.push("part = ?");
    bindings.push(part.toUpperCase());
  }

  const year = url.searchParams.get("year");
  if (year) {
    filters.push("year = ?");
    bindings.push(Number.parseInt(year, 10));
  }

  const query = url.searchParams.get("q");
  if (query) {
    filters.push("title LIKE ?");
    bindings.push(`%${query}%`);
  }

  const subject = url.searchParams.get("subject");
  if (subject) {
    filters.push(`
      EXISTS (
        SELECT 1
        FROM act_subjects
        JOIN subjects
          ON subjects.subject_iri = act_subjects.subject_iri
        WHERE act_subjects.part = acts.part
          AND act_subjects.year = acts.year
          AND act_subjects.issue_number = acts.issue_number
          AND act_subjects.act_number = acts.act_number
          AND subjects.slug = ?
      )
    `);
    bindings.push(subject);
  }

  const hasPdf = url.searchParams.get("has_pdf");
  if (hasPdf === "true") {
    filters.push("has_pdf = 1");
  } else if (hasPdf === "false") {
    filters.push("has_pdf = 0");
  }

  const limit = Math.min(parsePositiveInt(url.searchParams.get("limit"), 20), 100);

  let sql = `
    SELECT
      part,
      year,
      issue_number,
      act_number,
      position,
      eli,
      title,
      document_type_iri,
      passed_by_iri,
      publication_date,
      document_date,
      pdf_url,
      canonical_url,
      amendment_kind,
      resolved_target_eli,
      resolution_confidence,
      source_layer,
      raw_r2_key,
      has_pdf
    FROM acts
  `;

  if (filters.length > 0) {
    sql += ` WHERE ${filters.join(" AND ")}`;
  }

  sql += `
    ORDER BY
      COALESCE(publication_date, document_date, '') DESC,
      year DESC,
      issue_number DESC,
      position ASC,
      act_number ASC
    LIMIT ?
  `;
  bindings.push(limit);

  const result = await env.DB.prepare(sql).bind(...bindings).all<Record<string, JsonValue>>();
  return json({
    items: result.results ?? [],
    next_cursor: null,
  });
}

async function handleActDetail(pathname: string, env: Env): Promise<Response> {
  const parts = pathname.split("/").filter(Boolean);
  if (parts.length !== 6) {
    return notFound("Act route not found");
  }

  const [, , apiPart, yearValue, issueValue, actNumber] = parts;
  const year = Number.parseInt(yearValue, 10);
  const issueNumber = Number.parseInt(issueValue, 10);

  if (!Number.isFinite(year) || !Number.isFinite(issueNumber)) {
    return badRequest("Invalid act identifier");
  }

  const record = await env.DB.prepare(
    `
      SELECT
        part,
        year,
        issue_number,
        act_number,
        position,
        eli,
        title,
        document_type_iri,
        passed_by_iri,
        publication_date,
        document_date,
        pdf_url,
        canonical_url,
        amendment_kind,
        target_title_guess,
        resolved_target_eli,
        resolved_target_title,
        resolution_confidence,
        resolution_method,
        source_layer,
        raw_r2_key,
        embodiments_json,
        has_pdf,
        created_at,
        updated_at
      FROM acts
      WHERE part = ? AND year = ? AND issue_number = ? AND act_number = ?
      LIMIT 1
    `,
  )
    .bind(apiPart.toUpperCase(), year, issueNumber, actNumber)
    .first<Record<string, JsonValue>>();

  if (!record) {
    return notFound("Act not found");
  }

  return json(record);
}

async function handleSubjectList(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  const scheme = url.searchParams.get("scheme");
  const limit = Math.min(parsePositiveInt(url.searchParams.get("limit"), 50), 200);

  let sql = `
    SELECT
      subjects.subject_iri,
      subjects.scheme,
      subjects.label,
      subjects.slug,
      COUNT(act_subjects.subject_iri) AS act_count
    FROM subjects
    LEFT JOIN act_subjects
      ON act_subjects.subject_iri = subjects.subject_iri
  `;
  const bindings: unknown[] = [];
  if (scheme) {
    sql += ` WHERE subjects.scheme = ?`;
    bindings.push(scheme);
  }
  sql += `
    GROUP BY subjects.subject_iri, subjects.scheme, subjects.label, subjects.slug
    ORDER BY act_count DESC, subjects.slug ASC
    LIMIT ?
  `;
  bindings.push(limit);

  const result = await env.DB.prepare(sql).bind(...bindings).all<Record<string, JsonValue>>();
  return json({
    items: result.results ?? [],
    next_cursor: null,
  });
}

async function handleSubjectDetail(pathname: string, env: Env): Promise<Response> {
  const parts = pathname.split("/").filter(Boolean);
  if (parts.length !== 4 && parts.length !== 5) {
    return notFound("Subject route not found");
  }

  const slug = parts[3];
  const subject = await env.DB.prepare(
    `
      SELECT
        subjects.subject_iri,
        subjects.scheme,
        subjects.label,
        subjects.slug,
        COUNT(act_subjects.subject_iri) AS act_count
      FROM subjects
      LEFT JOIN act_subjects
        ON act_subjects.subject_iri = subjects.subject_iri
      WHERE subjects.slug = ?
      GROUP BY subjects.subject_iri, subjects.scheme, subjects.label, subjects.slug
      LIMIT 1
    `,
  ).bind(slug).first<Record<string, JsonValue>>();

  if (!subject) {
    return notFound("Subject not found");
  }

  if (parts[4] === "acts") {
    const acts = await env.DB.prepare(
      `
        SELECT
          acts.part,
          acts.year,
          acts.issue_number,
          acts.act_number,
          acts.position,
          acts.eli,
          acts.title,
          acts.document_type_iri,
          acts.passed_by_iri,
          acts.publication_date,
          acts.document_date,
          acts.pdf_url,
          acts.canonical_url,
          acts.amendment_kind,
          acts.resolved_target_eli,
          acts.resolution_confidence,
          acts.source_layer,
          acts.raw_r2_key,
          acts.has_pdf
        FROM acts
        JOIN act_subjects
          ON act_subjects.part = acts.part
         AND act_subjects.year = acts.year
         AND act_subjects.issue_number = acts.issue_number
         AND act_subjects.act_number = acts.act_number
        JOIN subjects
          ON subjects.subject_iri = act_subjects.subject_iri
        WHERE subjects.slug = ?
        ORDER BY
          COALESCE(acts.publication_date, acts.document_date, '') DESC,
          acts.year DESC,
          acts.issue_number DESC,
          acts.position ASC,
          acts.act_number ASC
        LIMIT 100
      `,
    ).bind(slug).all<Record<string, JsonValue>>();

    return json({
      subject,
      items: acts.results ?? [],
      next_cursor: null,
    });
  }

  return json(subject);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);

    if (url.pathname === "/") {
      return json({
        ok: true,
        service: "nn-api-worker",
        version: "v1",
        docs_url: `${url.origin}/docs`,
        openapi_url: `${url.origin}/openapi.json`,
      });
    }

    if (url.pathname === "/openapi.json") {
      return json(buildOpenApi(url.origin));
    }

    if (url.pathname === "/docs" || url.pathname === "/swagger") {
      return html(renderSwaggerHtml(`${url.origin}/openapi.json`));
    }

    if (url.pathname === "/v1/health") {
      return json({
        ok: true,
        service: "nn-api-worker",
        version: "v1",
      });
    }

    if (url.pathname === "/v1/status") {
      return handleStatus(env);
    }

    if (url.pathname === "/v1/issues") {
      return handleIssueList(request, env);
    }

    if (url.pathname.startsWith("/v1/issues/")) {
      return handleIssueDetail(url.pathname, env);
    }

    if (url.pathname === "/v1/acts") {
      return handleActList(request, env);
    }

    if (url.pathname === "/v1/subjects") {
      return handleSubjectList(request, env);
    }

    if (url.pathname.startsWith("/v1/subjects/")) {
      return handleSubjectDetail(url.pathname, env);
    }

    if (url.pathname.startsWith("/v1/acts/")) {
      return handleActDetail(url.pathname, env);
    }

    return notFound("Route not found");
  },
};
