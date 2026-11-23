-- Aspect and issue codes for fashion reviews. Edit to match the team's final list
-- before running any LLM extraction (the prompt uses the same codes).
-- psql -d unfiltered -f sql/02_seed_lookups.sql

INSERT INTO aspect (aspect_code, label) VALUES
    ('fit',       'Fit and sizing'),
    ('quality',   'Build quality and durability'),
    ('color',     'Color and appearance'),
    ('material',  'Material, fabric and comfort'),
    ('accuracy',  'Matches the listing and photos'),
    ('value',     'Price and value for money'),
    ('shipping',  'Shipping, packaging and seller');

INSERT INTO issue (issue_code, aspect_code, label) VALUES
    ('runs_small',               'fit',      'Runs small'),
    ('runs_large',               'fit',      'Runs large'),
    ('inconsistent_sizing',      'fit',      'Sizing inconsistent with the chart or between items'),
    ('poor_stitching',           'quality',  'Poor stitching or seams'),
    ('wore_out_quickly',         'quality',  'Holes, pilling or broke after little use or washing'),
    ('defective_on_arrival',     'quality',  'Defective or damaged when it arrived'),
    ('color_differs_from_photo', 'color',    'Color looks different from the photo'),
    ('faded_or_bled',            'color',    'Color faded or bled after washing'),
    ('thin_or_see_through',      'material', 'Fabric thinner or more see-through than expected'),
    ('uncomfortable_fabric',     'material', 'Itchy, stiff or uncomfortable fabric'),
    ('shrank',                   'material', 'Shrank after washing'),
    ('not_as_described',         'accuracy', 'Style, length or details differ from the listing'),
    ('not_authentic',            'accuracy', 'Seems fake or counterfeit'),
    ('overpriced',               'value',    'Not worth the price'),
    ('late_or_lost',             'shipping', 'Arrived late or never arrived'),
    ('wrong_item',               'shipping', 'Wrong item, size or color sent');
