import React, { useState } from "react";
import { Modal, Pressable, StyleSheet, Text, TextInput, View, useColorScheme } from "react-native";
import { getSocionTheme, type SocionThemePalette } from "../theme/socionTheme";

export interface MobileCallDisposition {
  number: string;
  result: string;
  notes: string;
}

const styles = StyleSheet.create({
  card: { borderRadius: 16, padding: 16 },
  eyebrow: { fontSize: 11, fontWeight: "700", textTransform: "uppercase" },
  heading: { marginTop: 4, fontSize: 18, fontWeight: "700", color: "#FFFFFF" },
  row: { marginTop: 12, flexDirection: "row", gap: 8 },
  input: { flex: 1, borderRadius: 8, paddingHorizontal: 12, paddingVertical: 8 },
  dialBtn: { borderRadius: 8, paddingHorizontal: 16, paddingVertical: 8, justifyContent: "center" },
  dialBtnText: { fontWeight: "700", color: "#FFFFFF" },
  backdrop: { flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(0,0,0,0.55)", padding: 16 },
  sheet: { borderRadius: 16, borderWidth: 1, padding: 16, gap: 12 },
  sheetTitle: { fontSize: 16, fontWeight: "700" },
  sheetInput: { borderRadius: 8, borderWidth: 1, paddingHorizontal: 12, paddingVertical: 8 },
  cancelBtn: { flex: 1, borderRadius: 8, borderWidth: 1, paddingVertical: 10, alignItems: "center" },
  submitBtn: { flex: 1, borderRadius: 8, paddingVertical: 10, alignItems: "center" },
});

export function SocionMobileTelephonyCard({
  theme,
  onSubmitDisposition,
}: {
  theme?: SocionThemePalette;
  onSubmitDisposition?: (payload: MobileCallDisposition) => void;
}): React.ReactElement {
  const systemScheme = useColorScheme();
  const activeTheme = theme ?? getSocionTheme(systemScheme === "dark" ? "dark" : "light");
  const [dialNumber, setDialNumber] = useState("+91");
  const [modalOpen, setModalOpen] = useState(false);
  const [result, setResult] = useState("Ring No Answer / Not Picked");
  const [notes, setNotes] = useState("");

  return (
    <View style={[styles.card, { backgroundColor: activeTheme.primary }]}>
      <Text style={[styles.eyebrow, { color: activeTheme.primarySoft }]}>
        SocionAI Mobile Dialer &amp; KPIs
      </Text>
      <Text style={styles.heading}>One-Tap Dial &amp; ACW</Text>
      <View style={styles.row}>
        <TextInput
          value={dialNumber}
          onChangeText={setDialNumber}
          placeholder="+91 98..."
          placeholderTextColor={activeTheme.textMuted}
          style={[
            styles.input,
            { backgroundColor: activeTheme.white, color: "#0F172A" },
          ]}
        />
        <Pressable
          onPress={() => setModalOpen(true)}
          accessibilityRole="button"
          accessibilityLabel="Dial number"
          style={[styles.dialBtn, { backgroundColor: activeTheme.success }]}
        >
          <Text style={styles.dialBtnText}>Dial</Text>
        </Pressable>
      </View>

      <Modal visible={modalOpen} transparent animationType="slide">
        <View style={styles.backdrop}>
          <View
            style={[
              styles.sheet,
              { backgroundColor: activeTheme.surface, borderColor: activeTheme.border },
            ]}
          >
            <Text style={[styles.sheetTitle, { color: activeTheme.textPrimary }]}>
              Call Disposition ({dialNumber})
            </Text>
            <TextInput
              value={result}
              onChangeText={setResult}
              placeholderTextColor={activeTheme.textMuted}
              style={[
                styles.sheetInput,
                {
                  borderColor: activeTheme.border,
                  backgroundColor: activeTheme.surfaceMuted,
                  color: activeTheme.textPrimary,
                },
              ]}
            />
            <TextInput
              value={notes}
              onChangeText={setNotes}
              placeholder="Disposition notes..."
              placeholderTextColor={activeTheme.textMuted}
              style={[
                styles.sheetInput,
                {
                  borderColor: activeTheme.border,
                  backgroundColor: activeTheme.surfaceMuted,
                  color: activeTheme.textPrimary,
                },
              ]}
            />
            <View style={styles.row}>
              <Pressable
                onPress={() => setModalOpen(false)}
                accessibilityRole="button"
                accessibilityLabel="Cancel call disposition"
                style={[styles.cancelBtn, { borderColor: activeTheme.border }]}
              >
                <Text style={{ color: activeTheme.textPrimary, fontWeight: "600" }}>Cancel</Text>
              </Pressable>
              <Pressable
                onPress={() => {
                  onSubmitDisposition?.({ number: dialNumber, result, notes });
                  setModalOpen(false);
                }}
                accessibilityRole="button"
                accessibilityLabel="Submit call disposition"
                style={[styles.submitBtn, { backgroundColor: activeTheme.primary }]}
              >
                <Text style={styles.dialBtnText}>Submit</Text>
              </Pressable>
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}
