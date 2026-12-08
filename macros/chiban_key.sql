{# 町字と地番を照合のキーにそろえる。analysis/municipal-coverage.sql と同じ規則 #}
{% macro town_key(expr) -%}
replace(replace(translate(regexp_replace({{ expr }}, '^大字', ''), '０１２３４５６７８９　', '0123456789 '), ' ', ''), 'ヶ', 'ケ')
{%- endmacro %}

{% macro lot_key(expr) -%}
replace(translate(trim({{ expr }}), '０１２３４５６７８９－　ｲﾛ', '0123456789- イロ'), ' ', '')
{%- endmacro %}
