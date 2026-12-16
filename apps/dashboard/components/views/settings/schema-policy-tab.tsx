"use client";

import type { SettingFieldSpec } from "@/lib/types";
import { SettingsBody, SettingsCard, SettingsHead } from "@/components/ui/settings";
import { PolicyFields } from "./policy-fields";

/** Generic policy card: heading + controls driven by the API field schema. */
export function SchemaPolicyTab({
  title,
  desc,
  fields,
  values,
  canEdit,
  onChange,
}: {
  title: string;
  desc: string;
  fields: SettingFieldSpec[];
  values: Record<string, unknown>;
  canEdit: boolean;
  onChange: (next: Record<string, unknown>) => void;
}) {
  return (
    <SettingsCard>
      <SettingsHead title={title} desc={desc} />
      <SettingsBody>
        <PolicyFields fields={fields} values={values} canEdit={canEdit} onChange={onChange} />
      </SettingsBody>
    </SettingsCard>
  );
}
