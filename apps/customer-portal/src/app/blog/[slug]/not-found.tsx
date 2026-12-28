import { BlogBackLink } from "../blog-back-link";

export default function PostNotFound() {
  return (
    <div className="space-y-3">
      <h1 className="text-3xl font-bold tracking-tight">Article not found</h1>
      <p className="text-[#334155] dark:text-[#CBD5E1]">This article may have moved or is no longer published.</p>
      <BlogBackLink />
    </div>
  );
}
