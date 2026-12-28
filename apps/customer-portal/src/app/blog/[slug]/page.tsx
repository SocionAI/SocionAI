import { notFound } from "next/navigation";
import { BlogBackLink } from "../blog-back-link";
import { formatPublishedDate, getPost } from "../posts";

export default async function BlogPostPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const post = await getPost(slug);
  if (!post) notFound();

  return (
    <>
      <BlogBackLink />
      <article className="mt-5 break-words">
        <header className="space-y-3 border-b border-[#CBD5E1] pb-6 dark:border-[#334155]">
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{post.title}</h1>
          <time dateTime={post.published_at} className="block text-sm text-[#475569] dark:text-[#CBD5E1]">
            {formatPublishedDate(post.published_at)}
          </time>
          <p className="text-lg leading-relaxed text-[#334155] dark:text-[#CBD5E1]">{post.summary}</p>
        </header>
        <div className="mt-6 max-w-prose space-y-5 text-base leading-relaxed sm:text-lg sm:leading-relaxed">
          {post.paragraphs.map((paragraph, index) => <p key={index}>{paragraph}</p>)}
        </div>
      </article>
    </>
  );
}
