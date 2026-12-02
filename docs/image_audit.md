# Stage 4 local image audit

All assets listed below are files under `frontend/public/images`. No product or
shop cover in the running catalogue uses a remote URL. Shop banners are
**representative category images** and are labelled as such in the UI; they are
not claimed to be photographs of the named businesses.

## Verification method

1. Source pages/structured data were checked for the exact product or category
   description before download.
2. Each candidate was converted to a local JPEG and shown in a contact sheet.
3. Each mapped candidate was screened in-browser with COCO-SSD person detection,
   MobileNet classification, MediaPipe face detection and MediaPipe hand
   detection. Any candidate with a person, face, hand or a mismatched source
   description was rejected and is not mapped.
4. Only files that passed all checks were copied into the library. Broken or
   unverifiable assets render as **Image unavailable** through `LocalImage`.
5. Every final library file was compared with its screened candidate: 28 of 32
   are byte-identical and the remaining 4 have an identical perceptual hash
   (0-bit dHash distance), so no image was substituted after screening.

Limitations: pixel-level visual inspection by the reviewing model was not
available in this environment. Exact-product claims therefore rest on source
page titles/structured data plus automated person, face, hand and object
screening. Representative photos are not claimed to be exact branded
packshots. All 32 mapped files were additionally loaded in a real browser and
returned non-zero natural dimensions.

## Actual verified local files

- Product photographs: **23** files in `frontend/public/images/products`
- Representative shop covers: **9** files in `frontend/public/images/shops`
- Total verified local files: **32**

## Product photographs

| Product name | Category | Image path | Verification status |
| --- | --- | --- | --- |
| Amul Taaza Toned Milk 1L | Dairy | `/images/products/amul-taaza-1l.jpg` | Verified exact packshot; JioMart page title/JSON-LD; no person/face/hand detected |
| Amul Gold Full Cream Milk 1L Pouch | Dairy | `/images/products/amul-gold-1l.jpg` | Verified exact pouch packshot; JioMart page title/JSON-LD; no person/face/hand detected |
| India Gate Super Basmati Rice 1kg | Rice & Grains | `/images/products/basmati-rice-1kg.jpg` | Verified exact 1 kg pack; JioMart page title/JSON-LD; no person/face/hand detected |
| Aashirvaad Shudh Chakki Atta 5kg | Flour & Atta | `/images/products/aashirvaad-atta-5kg.jpg` | Verified exact 5 kg pack; JioMart page title/JSON-LD; no person/face/hand detected |
| Parker Jotter Originals Ballpoint Pen (Pack of 4) | Pens | `/images/products/parker-jotter-pens.jpg` | Verified exact Parker pack; first-party Parker/Scene7 primary image; MobileNet ballpoint 0.988; no person/face/hand detected |
| boAt Airdopes 141 | Audio | `/images/products/boat-airdopes-141.jpg` | Verified exact model; boAt official page `og:image`/SKU; no person/face/hand detected |
| STANLEY PowerLock Tape Rule 5m/16ft | Measuring Tools | `/images/products/stanley-tape-measure.jpg` | Verified exact item STA-33-158; retailer structured data; no person/face/hand detected |
| Lakmé Absolute Luminous Skin Tint - C100 Cool Ivory | Foundation | `/images/products/lakme-skin-tint.jpg` | Verified exact shade/SKU; official Lakmé `featured_image`; no person/face/hand detected |
| Electric Kettle 1.5L | Appliances | `/images/products/electric-kettle.jpg` | Verified representative appliance photo; no person/face/hand detected |
| Oxford Crisp White Shirt | Shirts | `/images/products/oxford-shirt.jpg` | Verified representative product photo; no person/face/hand detected |
| Selvedge Relaxed Indigo Jeans | Denim | `/images/products/denim-jeans.jpg` | Verified folded-denim source caption; replaced an unverifiable candidate; no person/face/hand detected |
| Supima Crewneck T-Shirt - Sage Green | T-Shirts | `/images/products/supima-tshirt.jpg` | Verified folded flat-lay source caption; replaced a flagged image containing a person; no person/face/hand detected |
| Merino Wool Knitted Cardigan | Knitwear | `/images/products/merino-cardigan.jpg` | Verified representative knitwear photo; no person/face/hand detected |
| Farm Fresh Organic Avocado (Pack of 2) | Fresh Fruits | `/images/products/organic-avocado.jpg` | Verified representative produce photo; no person/face/hand detected |
| Desi A2 Cow Milk (1 Litre Glass Bottle) | Dairy | `/images/products/desi-a2-milk.jpg` | Verified representative dairy photo; no person/face/hand detected |
| Organic Cold-Pressed Mustard Oil (1L) | Pantry Oils | `/images/products/mustard-oil.jpg` | Verified representative bottle photo; no person/face/hand detected |
| Himalayan Pink Rock Salt (1kg Pouch) | Spices & Seasoning | `/images/products/pink-salt.jpg` | Verified representative product photo; no person/face/hand detected |
| Infrared Digital Non-Contact Thermometer | Medical Devices | `/images/products/digital-thermometer.jpg` | Verified representative device photo; no person/face/hand detected |
| Vitamin C + Zinc Effervescent Immunity Tablets (20 tabs) | Supplements | `/images/products/vitamin-tablets.jpg` | Verified representative product photo; no person/face/hand detected |
| Surgical First Aid Kit (45 Essential Pieces) | First Aid | `/images/products/first-aid-kit.jpg` | Verified representative kit photo; no person/face/hand detected |
| Caramel Cold Brew Float | Cold Beverages | `/images/products/cold-brew.jpg` | Verified food/drink-only photo; no person/face/hand detected |
| Sourdough Avocado & Poached Egg Toast | Brunch Dishes | `/images/products/avocado-toast.jpg` | Verified food-only photo; no person/face/hand detected |
| Almond Croissant & Dark Chocolate Swirl | Pastries | `/images/products/almond-croissant.jpg` | Verified food-only photo; no person/face/hand detected |

## Representative shop covers

| Shop / category use | Category | Image path | Verification status |
| --- | --- | --- | --- |
| Apex Threads & Co. | Clothing | `/images/shops/clothing-shop.jpg` | Representative clothing-store interior; explicitly not the actual business |
| FreshRoot Organics | Kirana / Grocery | `/images/shops/grocery-shop.jpg` | Representative grocery shelves; explicitly not the actual business |
| Curie Health & Pharmacy | Medical Store | `/images/shops/medical-shop.jpg` | Representative medical shelves; explicitly not the actual business |
| Café Artisan & Bistro | Restaurants & Cafes | `/images/shops/cafe-shop.jpg` | Representative empty café interior; explicitly not the actual business |
| QuickBite Express | Restaurants & Cafes | `/images/shops/restaurant-shop.jpg` | Representative food-only photo; explicitly not the actual business |
| Campus Stationery Hub | Stationery & Books | `/images/shops/stationery-shop.jpg` | Representative pen shelves; explicitly not the actual business |
| Signal Electronics | Electronics | `/images/shops/electronics-shop.jpg` | Representative electronics display; explicitly not the actual business |
| Iron grip Hardware | Hardware | `/images/shops/hardware-shop.jpg` | Representative tools/workshop display; explicitly not the actual business |
| Glow & Grace Cosmetics | Beauty & Cosmetics | `/images/shops/beauty-shop.jpg` | Representative cosmetics display; explicitly not the actual business |

`QuickBite Express` is a pending store in the seed data, so it is not listed in
the public shop directory; its representative cover remains in the library for
the restaurants category.

## Exact-product source URLs

| Product | Source page | Direct image |
| --- | --- | --- |
| Amul Taaza Toned Milk 1L | `https://www.jiomart.com/product/amul-taaza-homogenised-toned-milk-1-l-mffn0b-7521391` | `https://cdn1.jiomartjcp.com/v2/catalog-cloud/jiomar/original/images/othe/egurhk/.j/pg/0000000004900103111.jpg.358b038272.jpg` |
| Amul Gold Full Cream Milk 1L Pouch | `https://www.jiomart.com/product/amul-gold-full-cream-milk-1-l-pouch-mffn6n-7535057` | `https://cdn1.jiomartjcp.com/v2/catalog-cloud/jiomar/original/images/othe/egurhk/.j/pg/0000000005900026861.jpg.017c603d12.jpg` |
| India Gate Super Basmati Rice 1kg | `https://www.jiomart.com/product/india-gate-super-basmati-rice-1-kg-mffmvi-7511070` | `https://cdn1.jiomartjcp.com/v2/catalog-cloud/jiomar/original/images/othe/egurhk/.j/pg/0000000004900000041.jpg.f748b990c5.jpg` |
| Aashirvaad Shudh Chakki Atta 5kg | `https://www.jiomart.com/product/aashirvaad-shudh-whole-wheat-chakki-atta-5-kg-mr0mwm-132487249` | `https://cdn1.jiomartjcp.com/v2/catalog-cloud/jiomar/original/images/othe/egurhk/.j/pg/4900000381.jpg.24dd9dd971.jpg` |
| Parker Jotter Originals Ballpoint Pen (Pack of 4) | `https://www.parkerpen.com/writing-types/collections/jotter-originals/jotter-originals-ballpoint-pen/SP_1416854.html` | `https://s7d1.scene7.com/is/image/NewellBrands/2084405_parker_jotter_originals_image_01?wid=1000&hei=1000` |
| boAt Airdopes 141 | `https://www.boat-lifestyle.com/products/airdopes-141` | `https://www.boat-lifestyle.com/cdn/shop/files/AD141-FI_Grey01.png?v=1698391770` |
| STANLEY PowerLock Tape Rule 5m/16ft | `https://www.ballardindustrial.com/tape-rule-5m-16-ft-powerlock-metric-sta-33-158/` | `https://cdn11.bigcommerce.com/s-v3p1uerro5/images/stencil/1280x1280/products/22338/29658/IDW_IMAGE_2e3c2ea214b0b9b1a0f32cad765eced5b8c1587895cdb49b61456bbf6f704254__00217.1626816201.jpg?c=1` |
| Lakmé Absolute Luminous Skin Tint - C100 Cool Ivory | `https://www.lakmeindia.com/products/lakme-absolute-luminous-skin-tint-foundation` | `https://cdn.shopify.com/s/files/1/0014/3514/0183/files/29685_H-8901030971082.jpg?v=1695816973` |
| Selvedge Relaxed Indigo Jeans | `https://www.pexels.com/photo/stack-of-folded-denim-6764132/` | `https://images.pexels.com/photos/6764132/pexels-photo-6764132.jpeg?auto=compress&cs=tinysrgb&w=1200` |
| Supima Crewneck T-Shirt - Sage Green | `https://www.pexels.com/photo/flat-lay-of-mint-green-t-shirt-with-cotton-stems-34156905/` | `https://images.pexels.com/photos/34156905/pexels-photo-34156905.jpeg?auto=compress&cs=tinysrgb&w=1200` |
| Campus Stationery Hub cover | `https://www.pexels.com/photo/an-assortment-of-ballpens-on-shelves-8478408/` | `https://images.pexels.com/photos/8478408/pexels-photo-8478408.jpeg?auto=compress&cs=tinysrgb&w=1200` |

## Rejected candidates (not mapped)

| Candidate | Reason |
| --- | --- |
| `new-face-cream.jpg` | Person detected at 0.522; lifestyle/model risk |
| `new-jeans-candidate-a.jpg` | Source could not be verified as denim; sports-related metadata |
| `new-jeans-candidate-b.jpg` | Person detected at 0.751 |
| `new-jeans-candidate-c.jpg` | Person detected at 0.799 and hand detected |
| `p03-tshirt.jpg` | Person detected at 0.545 and hand detected |
| `new-shop-clothing.jpg` | Person detected at 0.630 |
| `new-shop-stationery.jpg` | Person detected at 0.942 and hand detected |

Failed downloads were also excluded: the original `p02-jeans` Unsplash URL
returned 404, the old Luxor pen URL timed out, the old STANLEY asset URL
returned 404, and the Unsplash screwdriver URL returned 404.

## Fallback behaviour

No mapped catalogue item currently lacks a verified file. If a file is removed,
renamed, or an API supplies a remote URL, `LocalImage` renders the exact text
**Image unavailable** and never shows a hotlink or a guessed replacement.
