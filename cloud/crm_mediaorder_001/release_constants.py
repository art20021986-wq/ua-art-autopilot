"""CRM-MEDIAORDER (crm_mediaorder_001) — task ids and package path in one place.

Backlog #4 (owner): a manager can reorder the photos/videos of a stage. Backend install — additive store migration
(media +pos column, mirroring route_type/europort self-healing) + reorder_media(id, dir, by) that swaps a media with
its stage-neighbour by a dense pos; _media_list orders by COALESCE(pos, id), id. Web: STAFF_POST gains 'media_order'
and staff_action routes it to store.reorder_media (manager-only; owner-only pay confirm untouched). No payments schema
or money change; logistics.db byte-snapshotted; money invariant asserted at the write boundary. The page controls
(◀ ▶ on each thumb) ship in the separate frontend package crm_mediaorder_front."""
PREVIEW_TASK = 'CRM-MEDIAORDER-PREFLIGHT-20270102-R2'
INSTALL_TASK = 'CRM-MEDIAORDER-INSTALL-20270102-R1'
PACKAGE = 'cloud/crm_mediaorder_001'
