-- One line of the Standard Investment Trust Fund's audited accounts, with both columns as numbers.
-- Brackets are negatives and a dash is nil. The kind says where the line sits: a primary statement or a note.
with lines as (
    select
        file,
        year::int as report_year,
        page::int as page,
        line::int as line,
        fund,
        context,
        nullif(note, '') as note,
        -- drop the note reference printed after some labels ("Investment Income 5 (i)", "Bank Balances 10")
        regexp_replace(label, '\s+[0-9]{1,2}\s*(\(?[ivx]+\))?$', '') as label,
        label as label_as_printed,
        amount_count::int as amount_count,
        -- in a fund's first year the note number column can be read as the current amount ("Bank Balances 8 345,454")
        case when current_text ~ '^[0-9]{1,2}$' and prior_text <> '' then prior_text else current_text end as current_text,
        case when current_text ~ '^[0-9]{1,2}$' and prior_text <> '' then null else nullif(prior_text, '') end as prior_text
    from {{ source('raw', 'accounts_lines') }}
),

classified as (
    select
        *,
        case
            when context like 'statement of comprehensive%' then 'income'
            when context like 'statement of financial position%' then 'position'
            when context like 'statement of changes%' then 'changes'
            when context like 'statement of cash%' then 'cash'
            when context ~ 'unit ?holder (balances|funds)' then 'holders_note'
            when note = '5(i)' or context = 'investment income' or (note = '5' and context = 'interest income') then 'income_note'
            when context ~ '^(financial assets at|fair value through profit|amorti[sz]ed cost|cash and cash equivalent|accounts receivable)' then 'asset_note'
            else 'other_note'
        end as kind,
        case when current_text = '-' then 0
             else (case when current_text like '(%' then -1 else 1 end) * replace(translate(current_text, '()', ''), ',', '')::numeric
        end as first_value,
        case when prior_text is null then null when prior_text = '-' then 0
             else (case when prior_text like '(%' then -1 else 1 end) * replace(translate(prior_text, '()', ''), ',', '')::numeric
        end as second_value,
        substring(label from '(20[0-9]{2})')::int as year_in_label
    from lines
),

-- The statement of changes prints each year as its own one-column block ("As at 1st January 2025 ... As at
-- 31 December 2025"), so a line there belongs to the year named by the nearest dated line at or above it.
blocks as (
    select *, count(year_in_label) over (partition by file, fund, page order by line) as block
    from classified
),

dated as (
    select *,
           case when kind = 'changes' then max(year_in_label) over (partition by file, fund, page, block) end as block_year
    from blocks
)

select
    file, report_year, page, line, fund, context, note, label, label_as_printed, amount_count, current_text, prior_text,
    kind,
    block_year,
    case when block_year is not null and block_year <> report_year then null else first_value end as current_value,
    case when block_year is not null and block_year = report_year - 1 then first_value
         when block_year is not null then null
         else second_value end as prior_value
from dated
