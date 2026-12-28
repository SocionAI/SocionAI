import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminCookiesPage() {
  return (
    <PublicComplianceLayout title="Admin Portal Cookie & Session Policy" eyebrow="Sessions">
      <p>
        SocionAI Administration uses strictly necessary HttpOnly, Secure, SameSite=Strict session cookies and active
        device session tracking for operator security.
      </p>
    </PublicComplianceLayout>
  );
}
