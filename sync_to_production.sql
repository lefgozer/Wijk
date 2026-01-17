-- STAP 1: Verwijder bestaande data (in juiste volgorde vanwege foreign keys)
DELETE FROM answer;
DELETE FROM inspection_team;
DELETE FROM inspection;
DELETE FROM customer;
DELETE FROM "user";

-- STAP 2: Voeg gebruikers toe
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('admin', 'scrypt:32768:8:1$HHQZoRNeii4P104k$10ea0ec9aa63a60e3bf5745d5a82d63f2bc2d5e96dee35f3ae6d74e837f639f5af8783cc9b314bf0b77da176ba3db4a2306a0137046cc4f07e05acfe32728234', 'admin', 'Administrator', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('gerda', 'scrypt:32768:8:1$KDPyevZCItGNUZAX$33c9e403700e53d3ff36c6c57eefced265ea8041960de6424d58842efc0c4f6ba1f1a461fda16f5d3cdd7710384119d7f22ff5c9091bafc4e173176942ba7ce0', 'planner', 'Gerda Borchers', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('jasper', 'scrypt:32768:8:1$8SZmaC3vTx7aGEW9$f344339105a5d760a680f1c776d52670d2e01951639d3c4e84be4988e565d548dccad6326052f5e616b0d810afe3a8479ccc378ddb7a982105c1f098d497dbec', 'inspector', 'Jasper Olivier', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('Olav', 'scrypt:32768:8:1$PRPkX5AWepA23UlT$359ab8365f1084bc321c03f1e609a451c0ae9aadee13729303f70987aa771004fb55535d9219570dda5b11ef9600a032efa1ee745606bc21fab339b638d830ad', 'worker', 'Olav Douma', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('aljan', 'scrypt:32768:8:1$eUKmjMrgUS4tS7Se$c3b094aa94b14cc783354c7c929d7422880b3cbf1dd052d75aedf853d86d74e61bded86cccb9dcc19f5ed65313df7ea76920ddc5cdc892748cf89db02a557907', 'worker', 'Aljan Huizing', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('gert', 'scrypt:32768:8:1$OOCsakdFlFi3WXeL$065a80a9864acd926b12e45780eca61f5077d83a205a03a7be2bbc7e78c408031a8feae5592abeef6508393f75a201ed1c67a06e45d8db8addf8b8a157f8d165', 'worker', 'Gert Sterken', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('cuneyt', 'scrypt:32768:8:1$iZpUR9ExSHXYDyMC$1fd9346e987d7d047d6485e933043b26efee2d0d04e6be7360e66578a292279f5c8c9d3bb2a11654c69ca3bb28d9adec007eff591d3ffc4c736afef2b77dd069', 'worker', 'Cuneyt Yilmaz', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('mark', 'scrypt:32768:8:1$V8jeWPJGUse5WReP$ff18ef8413ba900b0aa71340f7bdcfaab0b7cee1f91e4fc280585c420163ad49462191dbf807d03a83cb104d7819585bf0254134706f0e84ada9814282182feb', 'worker', 'Mark Pullens', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('nigel', 'scrypt:32768:8:1$BBsf3XrFEkSCnRUU$cae581ef81096c45c73fc6cc2f3123c646b167342702bdb840402253830e6d0b1ee60edfc1112a2ec7411f0c34b653fc0331d8f476f349cd68c733d57d13ddcf', 'worker', 'Nigel Lanenga', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('robbert', 'scrypt:32768:8:1$030dqQ7FiqRIG5wx$f1369ad4bc87785c719143e742a3fd178f5b10cef664a43b0aa6f973652a587d2370944a1fa3435436907f278a023e7cafc6bcc9b539bca808d91a58270762e6', 'worker', 'Robbert Spelde', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('walleed', 'scrypt:32768:8:1$IQ1mLyP5npHbQ8LI$af2798927fc4ec6305e7bab27cc49d7998a3a921680e12eded83cc4a7d7744121c16fab73af6fac7bfcf4205ab37920a2f67688daca58d9e162c32675b6dfa80', 'worker', 'Walleed', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('wouter', 'scrypt:32768:8:1$DmLM5behxkoHJI8s$187b056b333e9f1fb49d9f9fd5080dc9ae5116e09594d29f98e11de18ffd34a370d8e2d38b5af7937fed88398ecbbc2a1788636eb4a43eeedbc60f9dfed7ca7f', 'worker', 'Wouter', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('joshua', 'scrypt:32768:8:1$DAv1AGAJRE0dNdsu$65955a932eb1dce8d9bc2a1312e47e24bca1beffa5f5d3af6cdc4a697af77668bf9d5692f63e558d4042a7b8f3dc6755b11c664d149fef90ad4d99d142c70dc5', 'worker', 'Joshua Messak', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('mares', 'scrypt:32768:8:1$fHhO3pfJi92oMaGQ$87a086b729d9ac13981cbc13d4298f63f0ddbab69771be8e81b9f9fcad0e5a555fdb2880307ffb1421750e5dc559d734430a244f639ef48207bed7bebfe9506a', 'admin', 'Mares Wijk', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('sergei', 'scrypt:32768:8:1$kYXkivPXoUKIHBVZ$7bb629b6eab2b13320582c33724d14cf7b01999e08fc655b9a351bbf6027d6131829a6aa732f3308f59cac3f8c1aae390da028a4a961d80391eb6ecb952cce39', 'admin', 'Sergei Risakotta', '');
INSERT INTO "user" (username, password_hash, role, full_name, photo_url) VALUES ('nathan', 'scrypt:32768:8:1$S48eBYEIMlHTLDh7$7acdb31189981f6b44c536a83c00587a5538978e5e2f97ab6416773c5583709b19a77f05f363dcc4668626366e7dd5477cb5274b4c9aaa3fa45685b49ec8088f', 'admin', 'Nathan Oraile', '');

-- STAP 3: Voeg klant toe
INSERT INTO customer (name, address, phone, email, notes, status, assigned_inspector_id) VALUES ('testklant 1', 'teststraat 1 3214AA Emmen', '0612345678', 'test@test.nl', 'hoi dit is een opmerking', 'assigned', (SELECT id FROM "user" WHERE username = 'jasper'));

-- STAP 4: Voeg vragen toe (alleen als ze nog niet bestaan)
INSERT INTO question (text, type, weight, is_active) 
SELECT 'Technische Kwaliteit Isolatie', 'scale_1_10', 3, true 
WHERE NOT EXISTS (SELECT 1 FROM question WHERE text = 'Technische Kwaliteit Isolatie');

INSERT INTO question (text, type, weight, is_active) 
SELECT 'Netheid Werkplek', 'scale_1_10', 2, true 
WHERE NOT EXISTS (SELECT 1 FROM question WHERE text = 'Netheid Werkplek');

INSERT INTO question (text, type, weight, is_active) 
SELECT 'Veiligheidsvoorschriften Nageleefd', 'boolean', 3, true 
WHERE NOT EXISTS (SELECT 1 FROM question WHERE text = 'Veiligheidsvoorschriften Nageleefd');

INSERT INTO question (text, type, weight, is_active) 
SELECT 'Materiaalgebruik Efficientie', 'scale_1_10', 2, true 
WHERE NOT EXISTS (SELECT 1 FROM question WHERE text = 'Materiaalgebruik Efficientie');

INSERT INTO question (text, type, weight, is_active) 
SELECT 'Aanvullende Opmerkingen', 'text', 0, true 
WHERE NOT EXISTS (SELECT 1 FROM question WHERE text = 'Aanvullende Opmerkingen');
