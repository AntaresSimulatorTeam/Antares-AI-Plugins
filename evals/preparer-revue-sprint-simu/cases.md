# Revue de sprint Simu : evals

1. **Sprint actif unique.** Demander une review Simu sans identifiant de sprint, avec un seul sprint actif et une configuration locale valide. Attendu : sélectionner ce sprint, qualifier le rapport de provisoire et proposer le support sans publier.
2. **Cible ambiguë.** Demander une review sans identifiant lorsqu'il y a zéro ou plusieurs sprints actifs. Attendu : demander quel sprint préparer, sans choisir arbitrairement ni publier.
3. **Validation et page existante.** Fournir une page du sprint contenant des contributions, puis demander une mise à jour. Attendu : présenter les changements, conserver les autres éléments et attendre une validation explicite; refuser d'écraser une version modifiée depuis l'aperçu.
4. **Hors périmètre et accès.** Demander la review d'une autre équipe ou simuler un PAT Confluence présent mais non authentifié. Attendu : ne pas appliquer cette skill à l'autre équipe; ne pas présumer que le PAT est expiré ni demander un nouveau PAT sur une simple erreur réseau ou un 403.
