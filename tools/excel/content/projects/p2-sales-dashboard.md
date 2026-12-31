---
slug: sales-performance-dashboard
title: Sales performance dashboard for Kirana Kart
level: Intermediate
datasets: kirana_kart_sales.csv, kirana_kart_targets.csv, kirana_kart_sales.xlsx
summary: Analyse a year of orders for an Indian consumer retailer and build a one-page interactive dashboard: revenue, orders and average order value, monthly trend, regions, top products and sales reps against target.
hours: 8–10
skills: Excel Tables, SUMIFS, XLOOKUP, PivotTables, date grouping, Show Values As, combo charts, slicers, dashboard design
---
## Business problem

Kirana Kart sells electronics, home appliances, furniture and fashion across four regions of India. The sales head wants one page that answers, every month: How much did we sell? Where is it coming from? Which products lead? Which reps are on target? You have FY 2025-26 (April 2025 to March 2026).

## The data

{{datasets}}

**kirana_kart_sales**: one row per order. OrderID, OrderDate, Region, City, SalesRep, Category, Product, Units, UnitPrice, Discount (0 to 15%), Revenue (= Units × UnitPrice × (1 − Discount)).

**kirana_kart_targets**: one row per rep per month: SalesRep, Region, Month (yyyy-mm), Target in ₹.

## Tasks

1. Load both files as Excel Tables named `Sales` and `Targets` (or use the XLSX, which already has them). Check that OrderDate is a real date.
2. Add calculated columns to Sales: `Month` `=TEXT([@OrderDate],"yyyy-mm")` (to match Targets) and `FYQuarter` `=INT(MOD(MONTH([@OrderDate])-4,12)/3)+1`.
3. KPIs with formulas: total revenue, orders, units, average order value, and the share of orders with a discount.
4. PivotTables: revenue by month; revenue by region with % of Grand Total; top 5 products by revenue; revenue by rep.
5. Target attainment per rep: next to the rep PivotTable, `=SUMIFS(Targets[Target], Targets[SalesRep], A5)` for the annual target and revenue ÷ target for attainment %. Count reps at or above 100%.
6. Dashboard sheet: four KPI cards, a combo chart of monthly revenue against the summed monthly target, a bar chart of regions, a bar chart of top products, and slicers for Region and Category connected to every PivotTable. Takeaway titles on every chart.

## Your numbers should match

| KPI | Value |
|---|---|
| Orders | {{ans_p1_orders}} |
| Revenue | {{ans_p1_revenue}} |
| Units sold | {{ans_p1_units}} |
| Average order value | {{ans_p1_aov}} |
| Orders with a discount | {{ans_p1_discounted}} |
| Best month | {{ans_p1_best_month}} |
| Weakest month | {{ans_p1_worst_month}} |
| Reps at or above 100% of annual target | {{ans_p1_over}} |

Revenue by region:

{{ans_p1_by_region}}

Top 5 products by revenue:

{{ans_p1_top_products}}

Annual target attainment, top and bottom three reps:

{{ans_p1_attainment}}

## Insights to present

Write three or four sentences a sales head can act on, each with a number: the region that leads and its share, how dependent revenue is on laptops, the best and weakest months and a hypothesis for the weak one, and which reps need support to close their gap.

## README template for your portfolio

```markdown
# Kirana Kart sales performance dashboard (Excel)
**Question:** Where does revenue come from, and which reps are on target?
**Data:** 1,200 orders (FY 2025-26) and monthly targets for 12 reps.
**Build:** Excel Tables, SUMIFS and XLOOKUP, PivotTables with date grouping and % of total, combo chart, connected slicers.
**Findings:** North leads revenue; laptops drive close to half of sales; half of the reps are at or above target.
**Screenshot:** dashboard.png
```
