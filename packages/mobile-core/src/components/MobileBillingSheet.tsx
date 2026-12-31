import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Modal,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import type { CheckoutPreviewResponse } from "@socion/ts-types";
import { mobileApiRequest } from "../apiClient";
import type { SocionThemePalette } from "../theme/socionTheme";

export interface MobileBillingSheetProps {
  visible: boolean;
  onClose: () => void;
  apiBaseUrl: string;
  accessToken: string;
  organizationId: string;
  planCode: string;
  billingCycle?: string;
  theme: SocionThemePalette;
}

export function MobileBillingSheet({
  visible,
  onClose,
  apiBaseUrl,
  accessToken,
  organizationId,
  planCode,
  billingCycle = "MONTHLY",
  theme,
}: MobileBillingSheetProps): React.ReactElement {
  const [preview, setPreview] = useState<CheckoutPreviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [renewalMode, setRenewalMode] = useState<"AUTO_MANDATE" | "MANUAL">("AUTO_MANDATE");
  const [consent, setConsent] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!visible) return;
    setLoading(true);
    setMessage(null);
    mobileApiRequest<CheckoutPreviewResponse>(apiBaseUrl, "/api/v1/billing/checkout/preview", {
      method: "POST",
      accessToken,
      organizationId,
      body: {
        plan_code: planCode,
        billing_cycle: billingCycle,
        duration_months: 1,
        payment_provider: "mock",
        country_code: "IN",
      },
    })
      .then((res) => setPreview(res))
      .catch((err) => setMessage(err instanceof Error ? err.message : "Failed to load pricing."))
      .finally(() => setLoading(false));
  }, [visible, apiBaseUrl, accessToken, organizationId, planCode, billingCycle]);

  const handleProceed = async (): Promise<void> => {
    if (renewalMode === "AUTO_MANDATE" && !consent) {
      setMessage("Please accept recurring mandate authorization consent.");
      return;
    }
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/billing/checkout/start", {
        method: "POST",
        accessToken,
        organizationId,
        body: {
          plan_code: planCode,
          billing_cycle: billingCycle,
          duration_months: 1,
          payment_provider: "mock",
          country_code: "IN",
          renewal_mode: renewalMode,
          mandate_method_type: renewalMode === "AUTO_MANDATE" ? "UPI_AUTOPAY" : null,
          mandate_consent_accepted: renewalMode === "AUTO_MANDATE" ? consent : false,
        },
      });
      setMessage("Checkout staged. Trial starts only after verified payment webhook confirmation.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Checkout failed.");
    }
  };

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <ScrollView style={{ flex: 1, backgroundColor: theme.surface }} contentContainerStyle={styles.body}>
        <View style={styles.header}>
          <Text style={[styles.title, { color: theme.textPrimary }]}>Checkout Summary</Text>
          <TouchableOpacity onPress={onClose}>
            <Text style={{ color: theme.textMuted, fontSize: 18 }}>✕</Text>
          </TouchableOpacity>
        </View>
        {loading && <ActivityIndicator color={theme.primary} />}
        {message && <Text style={[styles.note, { color: theme.primary }]}>{message}</Text>}
        {preview && (
          <View style={{ gap: 10 }}>
            <Text style={{ color: theme.textPrimary, fontWeight: "700" }}>{preview.plan_name}</Text>
            <Text style={{ color: theme.textMuted, fontSize: 12 }}>{preview.trial_rule_summary}</Text>
            <View style={[styles.box, { borderColor: theme.border }]}>
              <Text style={{ color: theme.textPrimary }}>Normal Price: {preview.currency} {preview.original_price}</Text>
              <Text style={{ color: "#0F766E", fontWeight: "700" }}>
                Month 1 Discount ({preview.promo_discount_percent}%): - {preview.currency} {preview.discount_amount}
              </Text>
              <Text style={{ color: theme.textPrimary }}>Tax ({preview.tax_rate_percent}%): {preview.currency} {preview.tax_amount}</Text>
              <Text style={{ color: theme.textPrimary, fontWeight: "700", fontSize: 16, marginTop: 6 }}>
                Pay Today (Month 1): {preview.currency} {preview.first_month_payable_amount}
              </Text>
              <Text style={{ color: theme.textPrimary, fontWeight: "700", marginTop: 6 }}>
                Month 2+ Regular Price: {preview.currency} {preview.recurring_payment_amount} / {preview.billing_cycle}
              </Text>
            </View>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <TouchableOpacity
                style={[styles.modeBtn, { borderColor: renewalMode === "AUTO_MANDATE" ? theme.primary : theme.border }]}
                onPress={() => setRenewalMode("AUTO_MANDATE")}
              >
                <Text style={{ color: theme.textPrimary, fontWeight: "600", fontSize: 12 }}>Auto Mandate</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.modeBtn, { borderColor: renewalMode === "MANUAL" ? theme.primary : theme.border }]}
                onPress={() => setRenewalMode("MANUAL")}
              >
                <Text style={{ color: theme.textPrimary, fontWeight: "600", fontSize: 12 }}>Manual Renewal</Text>
              </TouchableOpacity>
            </View>
            {renewalMode === "AUTO_MANDATE" && (
              <TouchableOpacity onPress={() => setConsent((c) => !c)}>
                <Text style={{ color: theme.textPrimary, fontSize: 12 }}>
                  {consent ? "☑" : "☐"} I authorize recurring debit up to {preview.currency} {preview.recurring_payment_amount} starting Month 2.
                </Text>
              </TouchableOpacity>
            )}
            <TouchableOpacity
              style={[styles.cta, { backgroundColor: theme.primary }]}
              onPress={() => void handleProceed()}
            >
              <Text style={styles.ctaText}>Proceed to Authorization</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  body: { padding: 20, gap: 12 },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  title: { fontSize: 20, fontWeight: "700" },
  box: { borderWidth: 1, borderRadius: 12, padding: 14, gap: 4 },
  modeBtn: { flex: 1, borderWidth: 1.5, borderRadius: 10, padding: 10, alignItems: "center" },
  cta: { borderRadius: 10, padding: 14, alignItems: "center", marginTop: 8 },
  ctaText: { color: "#FFFFFF", fontWeight: "700" },
  note: { fontSize: 12, fontWeight: "600" },
});
