"use client";

import { NewsletterUnsubscribeAction } from "@socion/ui";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function NewsletterUnsubscribePage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="Newsletter Unsubscribe"
      eyebrow="Email Preferences"
    >
      <NewsletterUnsubscribeAction portalScope="customer" />
    </PublicComplianceLayout>
  );
}
