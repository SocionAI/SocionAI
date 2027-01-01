import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import BlogPostPage from "../app/blog/[slug]/page";
import { getPost, listPosts } from "../app/blog/posts";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("accepts a successful empty public feed without inventing posts", async () => {
  vi.stubEnv("API_INTERNAL_URL", "http://api.test:8000");
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(Response.json({ data: [] })));

  await expect(listPosts()).resolves.toEqual([]);
});

it("loads public post details anonymously and renders paragraph markup as text", async () => {
  const fetchMock = vi.fn().mockResolvedValueOnce(Response.json({
    data: {
      slug: "first-post",
      title: "First post",
      summary: "A short introduction",
      published_at: "2026-07-01T08:00:00Z",
      paragraphs: ["<strong>Plain text</strong>"],
    },
  }));
  vi.stubEnv("API_INTERNAL_URL", "http://api.test:8000");
  vi.stubGlobal("fetch", fetchMock);

  const html = renderToStaticMarkup(await BlogPostPage({ params: Promise.resolve({ slug: "first-post" }) }));

  expect(fetchMock).toHaveBeenCalledWith(new URL("http://api.test:8000/api/v1/public/blog/posts/first-post"), expect.objectContaining({
    method: "GET",
    credentials: "omit",
    headers: { Accept: "application/json" },
  }));
  expect(html).toContain("&lt;strong&gt;Plain text&lt;/strong&gt;");
  expect(html).not.toContain("<strong>Plain text</strong>");

  fetchMock.mockResolvedValueOnce(new Response(null, { status: 404 }));
  await expect(getPost("missing")).resolves.toBeNull();
});
