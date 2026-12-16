import React, { useState } from "react";
import { Modal, Pressable, StyleSheet, Text, View } from "react-native";

export interface MobileCardHintSpec {
  what: string;
  when: string;
  why: string;
  formula?: string;
}

export interface MobileInfoHintProps {
  title: string;
  hint: MobileCardHintSpec;
  testID?: string;
}

export function MobileInfoHint({
  title,
  hint,
  testID = "mobile-info-hint",
}: MobileInfoHintProps): React.ReactElement {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Pressable
        testID={testID}
        accessibilityRole="button"
        accessibilityLabel={`About ${title}`}
        onPress={() => setOpen(true)}
        style={styles.trigger}
      >
        <Text style={styles.triggerText}>?</Text>
      </Pressable>

      <Modal
        visible={open}
        transparent
        animationType="fade"
        onRequestClose={() => setOpen(false)}
      >
        <View style={styles.backdrop}>
          <View style={styles.dialog}>
            <View style={styles.header}>
              <Text style={styles.title}>{title}</Text>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`Close ${title} details`}
                onPress={() => setOpen(false)}
                style={styles.closeBtn}
              >
                <Text style={styles.closeText}>×</Text>
              </Pressable>
            </View>

            <View style={styles.body}>
              <View>
                <Text style={styles.sectionLabel}>What</Text>
                <Text style={styles.sectionText}>{hint.what}</Text>
              </View>
              <View>
                <Text style={styles.sectionLabel}>When</Text>
                <Text style={styles.sectionText}>{hint.when}</Text>
              </View>
              <View>
                <Text style={styles.sectionLabel}>Why</Text>
                <Text style={styles.sectionText}>{hint.why}</Text>
              </View>
              {hint.formula ? (
                <View>
                  <Text style={styles.sectionLabel}>
                    Calculation / Formula
                  </Text>
                  <View style={styles.formulaBox}>
                    <Text style={styles.formulaText}>{hint.formula}</Text>
                  </View>
                </View>
              ) : null}
            </View>
          </View>
        </View>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  trigger: {
    width: 28,
    height: 28,
    alignItems: "center",
    justifyContent: "center",
    borderRadius: 14,
    borderWidth: 1,
    borderColor: "rgba(16, 13, 8, 0.2)",
    backgroundColor: "#FAF8F5",
  },
  triggerText: {
    fontSize: 12,
    fontWeight: "800",
    color: "#100D08",
  },
  backdrop: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "rgba(0, 0, 0, 0.5)",
    paddingHorizontal: 20,
  },
  dialog: {
    width: "100%",
    maxWidth: 448,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "#E5DDD2",
    backgroundColor: "#FFFFFF",
    padding: 20,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    borderBottomWidth: 1,
    borderBottomColor: "#E5DDD2",
    paddingBottom: 12,
  },
  title: {
    fontSize: 14,
    fontWeight: "800",
    letterSpacing: 0.5,
    color: "#100D08",
  },
  closeBtn: {
    borderRadius: 6,
    paddingHorizontal: 8,
    paddingVertical: 4,
  },
  closeText: {
    fontSize: 16,
    fontWeight: "700",
    color: "#94122C",
  },
  body: {
    marginTop: 12,
    gap: 12,
  },
  sectionLabel: {
    fontSize: 12,
    fontWeight: "700",
    color: "#94122C",
  },
  sectionText: {
    fontSize: 12,
    color: "rgba(16, 13, 8, 0.85)",
  },
  formulaBox: {
    marginTop: 4,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: "#E5DDD2",
    backgroundColor: "#FAF8F5",
    paddingHorizontal: 10,
    paddingVertical: 8,
  },
  formulaText: {
    fontSize: 11,
    color: "#100D08",
  },
});
