# inquisitor_nginx_config_unreadable

| | |
|---|---|
| Collecteur | [`nginx`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | `config_files` |

## Ce qu'elle mesure

Nombre de fichiers de configuration qui **existent** mais que l'agent n'a pas pu lire. Le fichier a été compté dans [`inquisitor_nginx_config_files`](inquisitor_nginx_config_files.md), sa lecture a échoué, et son contenu est donc absent des contrôles de posture.

La valeur 1 veut dire « je n'ai pas pu regarder », jamais « j'ai trouvé quelque chose ». C'est une métrique de dégradation de l'agent, pas un constat sur l'hôte, et c'est pourquoi elle ne porte pas le drapeau d'anomalie.

La conséquence est précise : chaque fichier illisible retire ses directives de la vue. Un `server_tokens off;` qui s'y trouvait n'est pas vu, donc [`inquisitor_nginx_server_tokens_on`](inquisitor_nginx_server_tokens_on.md) reste à 1 ; un `autoindex on;` qui s'y trouvait n'est pas vu non plus, donc [`inquisitor_nginx_autoindex_directives`](inquisitor_nginx_autoindex_directives.md) reste à 0. L'erreur peut aller dans les deux sens.

La cause ordinaire est un droit : l'agent tourne sans `CAP_DAC_OVERRIDE`, un fichier en mode 0600 appartenant à `root` reste donc hors de portée si le processus ne peut pas le lire autrement. Un lien symbolique cassé dans `sites-enabled` donne le même résultat.

## Alerte associée

Aucune règle livrée. Une règle locale sur `inquisitor_nginx_config_unreadable > 0` se défend sur un parc où la posture nginx est auditée : tant qu'elle n'est pas à zéro, les quatre séries de posture sont partielles.

## Trouver la source

```bash
ls -lL /etc/nginx/sites-enabled/ /etc/nginx/conf.d/
namei -l /etc/nginx/sites-enabled/default
inquisitor show --collector nginx | grep config_unreadable
```

`ls -lL` suit les liens et affiche un `cannot access` pour un lien cassé, cause la plus fréquente. `namei -l` déroule les permissions de chaque composant du chemin, ce qui montre un répertoire parent fermé. La troisième commande rejoue la lecture immédiatement, avec les droits de l'utilisateur courant : lancée en root, elle peut réussir là où l'agent échoue.

## Faux positif

Aucun faux positif au sens strict, mais une subtilité : un lien symbolique cassé dans `sites-enabled` est aussi, pour nginx lui-même, un vhost inexistant. La métrique signale alors un fichier que le serveur n'utilise pas davantage. Nettoyez le lien ; rien d'autre n'est à corriger.

Un fichier en cours d'écriture par un outil de configuration au moment exact du run peut échouer une fois puis redevenir lisible au run suivant.
