import { renderToStaticMarkup } from "react-dom/server";
import { prerender } from "react-dom/static";
import { afterEach, expect, it, vi } from "vitest";
import BlogPage from "../app/blog/page";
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

it("server-renders an honest empty state for a successful empty public feed", async () => {
  const fetchMock = vi.fn().mockResolvedValueOnce(Response.json({ data: [] }));
  vi.stubEnv("API_INTERNAL_URL", "http://api.test:8000");
  vi.stubGlobal("fetch", fetchMock);

  const { prelude } = await prerender(BlogPage());
  const html = await new Response(prelude).text();

  expect(fetchMock).toHaveBeenCalledWith(new URL("http://api.test:8000/api/v1/public/blog/posts"), expect.objectContaining({
    method: "GET",
    credentials: "omit",
    headers: { Accept: "application/json" },
  }));
  expect(html).toContain("No posts yet");
  expect(html).toContain("Check back for new articles and product updates.");
  expect(html).not.toContain("temporarily unavailable");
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
