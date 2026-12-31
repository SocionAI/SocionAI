import { EmptyState, LoadingSpinner, PulseCard } from "@socion/ui";
import type { Metadata } from "next";
import { Suspense } from "react";
import { PostLink } from "./post-link";
import { formatPublishedDate, listPosts } from "./posts";

const description = "Product updates and practical marketing advice for customers.";

export const metadata: Metadata = { title: "SocionAI Blog", description };

async function BlogPosts() {
  const posts = await listPosts();
  if (posts.length === 0) {
    return <EmptyState title="No posts yet" description="Check back for new articles and product updates." />;
  }

  return (
    <ul className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
      {posts.map((post) => (
        <li key={post.slug} className="flex">
          <PulseCard className="w-full">
            <time dateTime={post.published_at} className="text-sm text-[#475569] dark:text-[#CBD5E1]">
              {formatPublishedDate(post.published_at)}
            </time>
            <h2 className="mt-1 text-xl font-bold break-words">
              <PostLink slug={post.slug} title={post.title} />
            </h2>
            <p className="mt-2 leading-relaxed break-words text-[#334155] dark:text-[#CBD5E1]">{post.summary}</p>
          </PulseCard>
        </li>
      ))}
    </ul>
  );
}

export default function BlogPage() {
  return (
    <>
      <header className="mb-8 space-y-2">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">SocionAI Blog</h1>
        <p className="text-base leading-relaxed text-[#334155] dark:text-[#CBD5E1]">{description}</p>
      </header>
      <Suspense fallback={<LoadingSpinner label="Loading blog posts" />}>
        <BlogPosts />
      </Suspense>
    </>
  );
}
