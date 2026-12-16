# Broadcast audience API (draft)

> Status: **frontend draft**. The dashboard already builds this payload from the
> real tags + contacts APIs (`apps/dashboard/lib/broadcast-payload.ts`). The
> backend endpoint and Kipps send contract land next; fields here are our own
> request contract, not a Kipps shape.

## Purpose

Bulk-message a tag-based audience. The dashboard resolves tags + union/intersect
for preview and explicit-contact exclusions; the server should re-resolve the
audience from the same inputs so the final recipient list is authoritative.

## Proposed endpoint

`POST /api/admin/broadcasts` — session auth, admin-only mutation, JSON body,
`Idempotency-Key` header (or `idempotencyKey` field) on retry.

## Request payload

```json
{
  "audience": {
    "mode": "union",
    "tagIds": ["tag_abc", "tag_def"],
    "ignore": {
      "contactIds": ["con_123"],
      "phones": ["+919876543210"]
    }
  },
  "message": null,
  "idempotencyKey": "broadcast:..."
}
```

### `audience`

| Field | Meaning |
| --- | --- |
| `mode` | `union`: contacts with at least one picked tag, deduped by contact. `intersect`: contacts with every picked tag. |
| `tagIds` | Picked tag ids from `/api/admin/tags`. |
| `ignore.contactIds` | Contacts unchecked in the recipient table. |
| `ignore.phones` | Same contacts' phone numbers, so either key can exclude a recipient. |

### `message`

`null` until the composer lands. Planned shape:

```json
{
  "kind": "template",
  "templateId": "tpl_...",
  "templateVariables": { "course": "Python for Class 9" },
  "text": null,
  "enforce24hWindow": true
}
```

`kind: "template"` is required outside WhatsApp's 24-hour window; `kind: "text"`
is only valid for contacts inside the window. The server checks each contact's
last inbound message and records skipped/sent counts per contact.

## Response (planned)

Return the broadcast id, resolved recipient counts (matched / ignored / queued /
needs-template), and the created log entry. Errors use the standard API error
envelope.

## Notes

- Contacts can carry multiple tags, so a contact can belong to several selected
  pools; union dedupes by contact id.
- Removing a contact from a pool in the UI edits the contact's tags through the
  existing `/api/admin/contacts/{contactId}/tags/{tagId}` endpoint.
