# Gestion des examens - Module Odoo 20 Community

Module personnalisé `exam_management` pour la gestion et la planification des examens d'un établissement universitaire / école d'ingénieurs.

## Contexte

- Plateforme : Odoo 20 Community
- Nom technique du module : `exam_management`
- Version : `20.0.1.0.0`
- Dépendances : `base`, `mail`

## Objectif

Centraliser les salles, les intervenants, les épreuves et les sessions d'examens, puis accompagner la préparation d'une session jusqu'à la diffusion des emplois du temps et des affectations de surveillance.

## Périmètre fonctionnel

1. Gestion des salles : capacité, type, état, indisponibilités.
2. Gestion des surveillants : coordonnées, type, limites de charge (par jour / par session), indisponibilités, rattachement à un utilisateur Odoo.
3. Gestion des examens : intitulé, code, filière, niveau, semestre, groupes, créneau, effectif, durée, type (normal / rattrapage / contrôle).
4. Créneaux et sessions : dates, nombre minimum / maximum de surveillants par salle, temps de repos minimum.
5. Détection des conflits (bloquants) : salle occupée, surveillant en double, groupe en double, capacité de salle dépassée, salles / surveillants indisponibles, limites de charge, repos insuffisant.
6. Avertissements (non bloquants) : synthèse des anomalies d'un examen.
7. Affectation manuelle ou assistée des salles et des surveillants.
8. Assistant de disponibilité des salles par date et créneau.
9. Emploi du temps : liste, calendrier, recherche / regroupements, historique des affectations.
10. Rapports PDF et recherche.
11. Notifications aux surveillants : convocations et mises à jour par e-mail, suivi du statut d'envoi, notifications internes Odoo.

## Modèles (données)

| Modèle | Rôle |
| --- | --- |
| `exam.room` | Salle (nom, code, capacité, type, état) |
| `exam.room.unavailability` | Indisponibilité d'une salle |
| `exam.invigilator` | Surveillant (nom, matricule, e-mail, type, charges max, utilisateur lié) |
| `exam.invigilator.unavailability` | Indisponibilité d'un surveillant |
| `exam.program` | Filière |
| `exam.level` | Niveau |
| `exam.student.group` | Groupe d'étudiants (filière, niveau, effectif) |
| `exam.session` | Session d'examens (dates, règles, état brouillon / validé) |
| `exam.slot` | Créneau d'une session |
| `exam.exam` | Examen (matière, groupe(s), créneau, effectif, durée, type) |
| `exam.exam.room` | Affectation salle + surveillants d'un examen |
| `exam.notification` | Suivi des convocations / mises à jour envoyées |
| `exam.room.availability.wizard` / `exam.room.availability.line` | Assistant et résultat de disponibilité des salles (transients) |

## Sécurité et rôles

Deux groupes (`security/exam_security.xml`, droits dans `security/ir.access.csv`) :

- **Responsable** (`group_exam_manager`) : accès global, valide une session, seul habilité à modifier le planning d'une session validée, envoie les notifications, consulte l'ensemble des surveillances.
- **Surveillant** (`group_exam_invigilator`) : attribué automatiquement à tout utilisateur interne. Lecture seule de sa propre fiche, des examens validés où il surveille, gestion de ses indisponibilités futures. Les domaines d'accès bornent chaque utilisateur à ses propres données.

Les contrôles sensibles sont appliqués **côté serveur** (et pas seulement cachés dans l'interface) : validation / remise en brouillon d'une session, proposition et annulation d'affectation, envoi de notifications, restriction d'un non-responsable à ses propres surveillances dans les rapports.

## Menus

- **Gestion des examens**
  - Mes surveillances *(surveillant)*
  - Mes indisponibilités *(surveillant)*
  - Salles *(responsable)* → Liste des salles, Disponibilité
  - Surveillants, Sessions, Examens, Groupes, Planning, Historique des affectations *(responsable)*
  - Configuration *(responsable)* → Filières, Niveaux

## Rapports (QWeb PDF)

| Rapport | Modèle | Description |
| --- | --- | --- |
| Planning général | `exam.session` | Une ligne par examen (date, horaire, examen, groupes, salles, surveillants) |
| Plannings individuels | `exam.session` | Une page par surveillant (date, horaire, examen, salle, consignes) |
| Mon planning | `exam.invigilator` | Surveillances validées du surveillant (accessible depuis « Mes surveillances ») |
| Planning individuel (convocation) | `exam.invigilator` | Pièce jointe PDF des convocations (non exposé dans « Imprimer ») |

Un non-responsable ne voit, dans les rapports individuels et la convocation, que ses propres surveillances ; le responsable conserve l'accès complet.

## Recherche et filtres

- **Examens** : champ « Matière » (intitulé ou code) et filtre par période sur la date de début.
- **Planning** : filtres session / filière / niveau / groupe / surveillant, regroupements.
- **Historique des affectations** : recherche et regroupement par surveillant et par session (lecture seule).

## Notifications aux surveillants

- Envoi réservé au responsable, sur une session validée.
- Une convocation par surveillant (contenu et PDF individuels uniquement), puis notifications de mise à jour pour les surveillants impactés.
- Suivi du statut par ligne (En attente / Envoyé / Échec) avec le message d'erreur et le bouton « Renvoyer ».
- Surveillant sans e-mail : la ligne passe en **Échec** avec un message explicite.
- Lien « Consulter mes surveillances dans Odoo » ajouté aux e-mails lorsque le surveillant possède un compte Odoo.

## Structure du dépôt

```
custom_addons/
├── .gitignore
├── README.md
└── exam_management/
    ├── __init__.py
    ├── __manifest__.py
    ├── models/            # exam_room, exam_invigilator, exam_session, exam_exam, ...
    ├── report/            # planning_report.py + templates QWeb
    ├── security/          # exam_security.xml, ir.access.csv
    ├── static/src/js/     # form_controller.js (alerte suppression session validée)
    └── views/             # vues, actions et menus
```

## Installation

1. Ajouter le dépôt au `addons_path` dans `odoo.conf` (sans supprimer les chemins
   existants) :

   ```ini
   addons_path = C:\Program Files\Odoo 20.0.20261021\server\odoo\addons,C:\Projet_GI3\odoo_dev\custom_addons
   ```

2. Redémarrer le service Odoo :

   ```powershell
   Restart-Service -Name "odoo*"
   ```

3. Activer le mode développeur, puis **Applications → Mettre à jour la liste des applications**.
4. Rechercher « Gestion des examens » et cliquer sur **Installer**.

## Mise à jour du module

```powershell
& "C:\Program Files\Odoo 20.0.20261021\python\python.exe" "C:\Program Files\Odoo 20.0.20261021\server\odoo-bin" -c "C:\Program Files\Odoo 20.0.20261021\server\odoo.conf" -d ERP_GI3 -u exam_management --stop-after-init
```

Après une modification de code Python (modèles, rapports), redémarrer le service Odoo pour recharger le code.

## Dépendances

`base`, `mail` (voir `exam_management/__manifest__.py`).
