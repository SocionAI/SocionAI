"use client";

import { ErrorState } from "@socion/ui";
import { BlogBackLink } from "./blog-back-link";

export default function BlogError() {
  return (
    <div className="space-y-4">
      <h1 className="text-3xl font-bold tracking-tight">SocionAI Blog</h1>
      <ErrorState
        title="Could not load the blog"
        message="The blog is temporarily unavailable. Please try again."
        onRetry={() => window.location.reload()}
      />
      <BlogBackLink />
    </div>
  );
}
