// Used only by the blog's server components; never pass request headers to this API.
const POSTS_PATH = "/api/v1/public/blog/posts";

interface PostSummary {
  slug: string;
  title: string;
  summary: string;
  published_at: string;
}

interface Post extends PostSummary {
  paragraphs: string[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isSlug(value: unknown): value is string {
  return typeof value === "string" && value.length <= 80 && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value);
}

function isPostSummary(value: unknown): value is PostSummary {
  return isRecord(value) && isSlug(value.slug) && typeof value.title === "string"
    && typeof value.summary === "string" && typeof value.published_at === "string"
    && Number.isFinite(Date.parse(value.published_at));
}

function isPost(value: unknown): value is Post {
  if (!isRecord(value)) return false;
  const paragraphs = value.paragraphs;
  return isPostSummary(value) && Array.isArray(paragraphs)
    && paragraphs.every((paragraph: unknown) => typeof paragraph === "string");
}

function fetchPosts(path: string): Promise<Response> {
  const origin =
    process.env.API_INTERNAL_URL?.trim() ||
    process.env.NEXT_PUBLIC_API_URL?.trim() ||
    (process.env.NODE_ENV !== "production" ? "http://localhost:8000" : "");
  if (!origin) {
    return Promise.reject(
      new Error("API_INTERNAL_URL or NEXT_PUBLIC_API_URL must be configured in production."),
    );
  }
  return fetch(new URL(path, origin), {
    method: "GET",
    headers: { Accept: "application/json" },
    credentials: "omit",
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(8000),
  });
}

async function readData(response: Response): Promise<unknown> {
  if (!response.ok) throw new Error(`Public blog request failed (${response.status})`);
  const envelope: unknown = await response.json();
  return isRecord(envelope) ? envelope.data : undefined;
}

export async function listPosts(): Promise<PostSummary[]> {
  const data = await readData(await fetchPosts(POSTS_PATH));
  if (!Array.isArray(data) || !data.every(isPostSummary)) {
    throw new Error("Invalid public blog list response");
  }
  return data;
}

export async function getPost(slug: string): Promise<Post | null> {
  if (!isSlug(slug)) return null;
  const response = await fetchPosts(`${POSTS_PATH}/${encodeURIComponent(slug)}`);
  if (response.status === 404) return null;
  const data = await readData(response);
  if (!isPost(data)) throw new Error("Invalid public blog post response");
  return data;
}

const dateFormat = new Intl.DateTimeFormat("en", { dateStyle: "long", timeZone: "UTC" });

export function formatPublishedDate(publishedAt: string): string {
  return dateFormat.format(new Date(publishedAt));
}
