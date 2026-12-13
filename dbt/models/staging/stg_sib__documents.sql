-- Standard Investment Bank's published Mansa-X documents, one row each.
select
    file,
    kind,
    period::date as period_end,
    url,
    bytes::bigint as bytes,
    sha256
from {{ source('raw', 'sib_documents') }}
