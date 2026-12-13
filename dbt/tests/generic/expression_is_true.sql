{% test expression_is_true(model, expression, column_name=none) %}
-- rows where the expression is false or null fail the test
select * from {{ model }} where not coalesce(({{ expression }}), false)
{% endtest %}
