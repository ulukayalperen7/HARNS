CREATE INDEX ecb_reference_capture_lookup ON snapshots (
    json_extract(manifest, '$.instrument_id'),
    json_extract(json_extract(manifest, '$.details_json'), '$.start')
) WHERE json_extract(json_extract(manifest, '$.details_json'), '$.dataset_type') = 'ecb_reference_rates';
