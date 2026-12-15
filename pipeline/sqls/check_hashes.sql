SELECT s.id, s.mintcastiq_set_name, COUNT(DISTINCT c.id) AS cards, COUNT(DISTINCT sp.id) AS parallels, COUNT(DISTINCT ci.id) AS hashes
FROM public.v_sets s
LEFT JOIN public.cards c ON c.set_id = s.id
LEFT JOIN public.set_parallels sp ON sp.set_id = s.id
LEFT JOIN public.checklist_ingestions ci ON ci.set_id = s.id
WHERE s.manufacturer_set = 'Select'
GROUP BY s.id, s.mintcastiq_set_name
ORDER BY s.id;