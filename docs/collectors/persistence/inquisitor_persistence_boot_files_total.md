# inquisitor_persistence_boot_files_total

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `boot_config_paths`, `boot_image_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées de la famille « boot » : les petits fichiers de
`boot_config_paths` (`/etc/default/grub`, `/boot/grub/grub.cfg`) suivis sous
la forme `chemin:empreinte`, plus les images de `boot_image_paths`
(`/boot/vmlinuz-*`, `/boot/initrd.img-*`) suivies sous la forme
`chemin:taille:mtime`. Les images font des dizaines de mégaoctets : les
hacher dans le tier `slow` serait trop lent, et une reconstruction change de
toute façon leur taille et leur date. C'est un inventaire, aucune valeur
n'est anormale en soi.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat est porté par
[`inquisitor_persistence_boot_image_changed`](inquisitor_persistence_boot_image_changed.md).

## Trouver la source

```bash
ls -l /boot/vmlinuz-* /boot/initrd.img-* /boot/grub/grub.cfg /etc/default/grub
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
grep inquisitor_persistence_boot_files_total \
    /var/lib/prometheus/node-exporter/inquisitor_persistence.prom
```

Le `ls` donne les fichiers exactement comptés, avec les tailles et les dates
qui servent au suivi des images. La baseline, clé `boot_images`, liste les
entrées de référence. Le `.prom` donne la valeur publiée.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut. Une
installation de noyau ajoute une paire vmlinuz/initrd et fait donc monter ce
total de deux.
