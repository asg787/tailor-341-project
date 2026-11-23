# Dataset check: Amazon Review Data (2018), Clothing, Shoes and Jewelry

Run on 2026-11-22 20:51. Reviews counted from 2012 on.

## Products
- Products in metadata file: 2,685,059 (malformed lines skipped: 0; duplicate asin records: 3,704)
- Women's + Men's clothing products: 556,587 (Women: 384,537, Men: 172,050)
- Clothing products with a usable brand: 358,011 (64.3%); no brand: 198,576
- Branded clothing products with a numeric price: 59,855 (16.7%)
- Most common category paths (first 3 levels), to confirm the clothing filter:
      384,537  Clothing, Shoes & Jewelry > Women > Clothing
      368,006  Clothing, Shoes & Jewelry > Novelty & More > Clothing
      299,826  Clothing, Shoes & Jewelry > Women > Shoes
      298,372  Clothing, Shoes & Jewelry > Women > Jewelry
      172,050  Clothing, Shoes & Jewelry > Men > Clothing
      126,505  Clothing, Shoes & Jewelry > Men > Shoes
       94,133  Clothing, Shoes & Jewelry > Women > Accessories
       84,017  Clothing, Shoes & Jewelry > Men > Accessories
       69,858  Clothing, Shoes & Jewelry > Girls > Clothing
       65,936  Clothing, Shoes & Jewelry > Women > Handbags & Wallets
       62,166  Clothing, Shoes & Jewelry > Men > Watches
       60,345  Clothing, Shoes & Jewelry > Men > Jewelry
       56,459  Clothing, Shoes & Jewelry > Women > Watches
       52,201  Clothing, Shoes & Jewelry > Baby > Baby Girls
       46,093  Clothing, Shoes & Jewelry > Boys > Clothing

## Reviews
- Reviews in file: 32,292,099 (malformed: 0)
- Reviews of branded Women's/Men's clothing (all years): 4,635,846
- ... from 2012 on: 4,607,426
- Reviews per year: 2008: 2,258, 2009: 3,602, 2010: 6,102, 2011: 14,128, 2012: 38,342, 2013: 150,894, 2014: 449,172, 2015: 909,926, 2016: 1,438,493, 2017: 1,104,083, 2018: 516,516
- Star ratings (2012+): 1*: 9.4%, 2*: 7.2%, 3*: 11.4%, 4*: 19.1%, 5*: 52.9%
- With size/color info (style): 89.1%  | size: 84.1%  | color: 84.0%
- Most common style keys: 'Size:' 3,873,928, 'Color:' 3,868,206, 'Number of Items:' 20,240, 'Pattern:' 3,248, 'Material:' 1,960, 'Length:' 1,828, 'Style Name:' 839, 'Package Type:' 839
- Verified purchase: 95.0%  | has helpful votes: 10.5%  | has customer photo: 3.0%  | empty text: 0.1%

## Duplicates (estimated from a 1-in-20 hash sample)
- Amazon variant copies (same reviewer, day and text under another product): 4.4% of sampled reviews
- Identical text (40+ chars) posted by different reviewers: 45 distinct texts in a sample of 170,811 reviews

## Brands (2012+)
- Brands with at least 2,000 clothing reviews: 458
- Top 40 brands hold 757,857 reviews:
       47,608  U.S. Polo Assn.
       41,531  Hanes
       40,658  Allegra K
       29,835  Columbia
       24,672  Under Armour
       21,912  COCOSHIP
       21,234  TWINTH
       20,214  Port Authority
       19,967  Lock and Love
       19,850  Zeagoo
       19,576  Jerzees
       19,337  Warner's
       18,622  Hollywood Star Fashion
       18,306  Duofold
       18,265  ToBeInStyle
       18,235  H2H
       18,171  OCHENTA
       17,554  David Archy
       17,103  G2 Chic
       17,070  eVogues Apparel
       16,456  Rekucci
       16,452  MUXXN
       16,152  YIANNA
       15,863  Flexees
       15,507  The North Face
       14,932  Forever
       14,807  Urban CoCo
       14,489  Next Level
       14,244  Match
       14,095  Anni Coco
       14,095  Ekouaer
       13,971  ExOfficio
       13,768  ACEFAST INC
       13,652  Meaneor
       13,573  Avidlove
       13,433  Simlu
       13,321  Joe's USA
       13,189  Speedo
       13,093  Bella
       13,045  CHOiES record your inspired fashion

## Is this the right dataset?
- [PASS] At least 30 brands with 2,000+ clothing reviews (458)
- [FAIL] Price on at least 30% of branded clothing products (16.7%)
- [PASS] Size/color on at least 70% of clothing reviews (89.1%)
- [PASS] At least 100,000 reviews in the top 40 brands (757,857)
- [PASS] Some identical texts from different reviewers, for the trust checks (45)
