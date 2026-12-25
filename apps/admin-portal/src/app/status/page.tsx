import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminStatusPage() {
  return (
    <PublicComplianceLayout title="Control Plane & Infrastructure Status" eyebrow="Operations">
      <p>
        FastAPI Control Plane (:8000), PostgreSQL 16 RLS, Redis 7.2, Celery Workers, MinIO Storage, and all 3
        portals (:3000, :3001, :3002) are monitored under <code>/api/v1/health</code>.
      </p>
    </PublicComplianceLayout>
  );
}
