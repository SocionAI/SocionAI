import Link from "next/link";

export function BlogBackLink() {
  return (
    <Link
      href="/blog"
      className="inline-flex min-h-11 items-center rounded-sm font-semibold text-[var(--brand-primary)] underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 dark:text-[#2DD4BF]"
    >
      Back to the blog
    </Link>
  );
}
