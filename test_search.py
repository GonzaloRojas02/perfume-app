from scraper import search_perfumes

# Test "sauvage dior" - should only return Sauvage products from Dior
print("=== Testing 'sauvage dior' ===")
results = search_perfumes('sauvage dior')
print(f"Total: {len(results)}")
for p in results:
    print(f"  [{p.store}] {p.name} - {p.presentation_ml}ml - ${p.price_ars:,.0f}")

print()

# Test "invictus" - should only return Invictus products
print("=== Testing 'invictus' ===")
results = search_perfumes('invictus')
print(f"Total: {len(results)}")
for p in results:
    print(f"  [{p.store}] {p.name} - {p.presentation_ml}ml - ${p.price_ars:,.0f}")

print()

# Test "invictus victory" - should only return Invictus Victory line
print("=== Testing 'invictus victory' ===")
results = search_perfumes('invictus victory')
print(f"Total: {len(results)}")
for p in results:
    print(f"  [{p.store}] {p.name} - {p.presentation_ml}ml - ${p.price_ars:,.0f}")