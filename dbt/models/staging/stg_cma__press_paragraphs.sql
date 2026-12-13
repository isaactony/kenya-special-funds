-- One paragraph of a CMA press release.
select
    file,
    nullif(published, '')::date as published,
    title,
    paragraph::int as paragraph,
    text
from {{ source('raw', 'press_paragraphs') }}
