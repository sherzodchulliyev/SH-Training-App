"""
Management command to seed the Exercise library with ~50 exercises
covering all major muscle groups.

Usage: python manage.py populate_exercises
"""

from django.core.management.base import BaseCommand
from programs.models import Exercise


EXERCISES = [
    # ── CHEST ──
    {'name': 'Bench Press', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Triceps · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'BEGINNER', 'description': 'Flat barbell bench press. Arch back slightly, retract scapula, lower bar to mid-chest.'},
    {'name': 'Incline Bench Press', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Triceps · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Barbell press on a 30-45° incline bench.'},
    {'name': 'Dumbbell Bench Press', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Triceps · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Flat dumbbell press with full range of motion.'},
    {'name': 'Incline DB Fly', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Upper Chest', 'type': 'ISOLATION', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Incline dumbbell fly for upper chest isolation.'},
    {'name': 'Cable Crossover', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Ant. Delt', 'type': 'ISOLATION', 'equipment': 'Cable', 'difficulty': 'INTERMEDIATE', 'description': 'Cable crossover for chest squeeze at the bottom.'},
    {'name': 'Chest Dip', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Triceps · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Bodyweight', 'difficulty': 'INTERMEDIATE', 'description': 'Lean forward to target chest more than triceps.'},
    {'name': 'Machine Chest Press', 'primary_muscle_group': 'Chest', 'secondary_muscles': 'Triceps · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Seated machine press for chest.'},

    # ── BACK ──
    {'name': 'Barbell Row', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Lats · Rhomboids · Biceps', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Bent-over barbell row. Keep back flat, pull to lower ribcage.'},
    {'name': 'Pull-up', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Lats · Biceps · Rear Delt', 'type': 'COMPOUND', 'equipment': 'Bodyweight', 'difficulty': 'INTERMEDIATE', 'description': 'Overhand grip pull-up. Full dead hang to chin over bar.'},
    {'name': 'Lat Pulldown', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Lats · Biceps', 'type': 'COMPOUND', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Cable lat pulldown to upper chest.'},
    {'name': 'Cable Row', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Mid-back · Lats', 'type': 'COMPOUND', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Seated cable row with close-grip handle.'},
    {'name': 'T-Bar Row', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Lats · Rhomboids', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'T-bar row with chest-supported or landmine attachment.'},
    {'name': 'Dumbbell Row', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Lats · Biceps', 'type': 'COMPOUND', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Single-arm dumbbell row on a bench.'},
    {'name': 'Chin-up', 'primary_muscle_group': 'Back', 'secondary_muscles': 'Biceps · Lats', 'type': 'COMPOUND', 'equipment': 'Bodyweight', 'difficulty': 'INTERMEDIATE', 'description': 'Underhand grip chin-up. Emphasises biceps more than pull-up.'},

    # ── SHOULDERS ──
    {'name': 'Overhead Press', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Ant. Delt · Triceps', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Standing barbell overhead press. Brace core, press overhead.'},
    {'name': 'Dumbbell Shoulder Press', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Ant. Delt · Triceps', 'type': 'COMPOUND', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Seated or standing dumbbell shoulder press.'},
    {'name': 'Lateral Raise', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Medial Delt', 'type': 'ISOLATION', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Dumbbell lateral raise to shoulder height.'},
    {'name': 'Face Pull', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Rear Delt · Rotator Cuff', 'type': 'ACCESSORY', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Cable face pull for rear delt and shoulder health.'},
    {'name': 'Rear Delt Fly', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Rear Delt', 'type': 'ISOLATION', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Bent-over dumbbell reverse fly.'},
    {'name': 'Arnold Press', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Ant. Delt · Medial Delt', 'type': 'COMPOUND', 'equipment': 'Dumbbell', 'difficulty': 'INTERMEDIATE', 'description': 'Arnold press with rotation through the movement.'},
    {'name': 'Cable Lateral Raise', 'primary_muscle_group': 'Shoulders', 'secondary_muscles': 'Medial Delt', 'type': 'ISOLATION', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Single-arm cable lateral raise for constant tension.'},

    # ── QUADS ──
    {'name': 'Squat', 'primary_muscle_group': 'Quads', 'secondary_muscles': 'Glutes · Core', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Barbell back squat. Break at hips and knees simultaneously.'},
    {'name': 'Front Squat', 'primary_muscle_group': 'Quads', 'secondary_muscles': 'Glutes · Core', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'ADVANCED', 'description': 'Barbell front squat with clean grip or cross-arm grip.'},
    {'name': 'Leg Press', 'primary_muscle_group': 'Quads', 'secondary_muscles': 'Glutes', 'type': 'COMPOUND', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Leg press machine. Place feet shoulder-width.'},
    {'name': 'Leg Extension', 'primary_muscle_group': 'Quads', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Machine leg extension for quad isolation.'},
    {'name': 'Bulgarian Split Squat', 'primary_muscle_group': 'Quads', 'secondary_muscles': 'Glutes', 'type': 'COMPOUND', 'equipment': 'Dumbbell', 'difficulty': 'INTERMEDIATE', 'description': 'Rear-foot-elevated split squat with dumbbells.'},
    {'name': 'Goblet Squat', 'primary_muscle_group': 'Quads', 'secondary_muscles': 'Glutes · Core', 'type': 'COMPOUND', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Dumbbell goblet squat held at the chest.'},

    # ── HAMSTRINGS ──
    {'name': 'Deadlift', 'primary_muscle_group': 'Hamstrings', 'secondary_muscles': 'Glutes · Back', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Conventional barbell deadlift. Hinge at the hips, flat back.'},
    {'name': 'Romanian Deadlift', 'primary_muscle_group': 'Hamstrings', 'secondary_muscles': 'Glutes', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Romanian deadlift with slight knee bend, feel hamstring stretch.'},
    {'name': 'Leg Curl', 'primary_muscle_group': 'Hamstrings', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Lying or seated leg curl machine.'},
    {'name': 'Stiff Leg Deadlift', 'primary_muscle_group': 'Hamstrings', 'secondary_muscles': 'Glutes · Lower Back', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Stiff-legged deadlift with minimal knee bend.'},
    {'name': 'Good Morning', 'primary_muscle_group': 'Hamstrings', 'secondary_muscles': 'Lower Back · Glutes', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'ADVANCED', 'description': 'Barbell good morning — hinge at hips with bar on back.'},

    # ── GLUTES ──
    {'name': 'Hip Thrust', 'primary_muscle_group': 'Glutes', 'secondary_muscles': 'Hamstrings', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'BEGINNER', 'description': 'Barbell hip thrust off a bench. Squeeze at the top.'},
    {'name': 'Glute Bridge', 'primary_muscle_group': 'Glutes', 'secondary_muscles': 'Hamstrings', 'type': 'ISOLATION', 'equipment': 'Bodyweight', 'difficulty': 'BEGINNER', 'description': 'Bodyweight or loaded glute bridge on the floor.'},
    {'name': 'Cable Pull-Through', 'primary_muscle_group': 'Glutes', 'secondary_muscles': 'Hamstrings', 'type': 'ACCESSORY', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Cable pull-through for glute activation.'},

    # ── CALVES ──
    {'name': 'Calf Raise', 'primary_muscle_group': 'Calves', 'secondary_muscles': 'Gastrocnemius', 'type': 'ACCESSORY', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Standing calf raise on a machine or platform.'},
    {'name': 'Seated Calf Raise', 'primary_muscle_group': 'Calves', 'secondary_muscles': 'Soleus', 'type': 'ACCESSORY', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Seated calf raise targeting the soleus.'},

    # ── BICEPS ──
    {'name': 'Barbell Curl', 'primary_muscle_group': 'Biceps', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Barbell', 'difficulty': 'BEGINNER', 'description': 'Standing barbell curl with controlled eccentric.'},
    {'name': 'Hammer Curl', 'primary_muscle_group': 'Biceps', 'secondary_muscles': 'Brachialis', 'type': 'ISOLATION', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Neutral-grip dumbbell curl for brachialis emphasis.'},
    {'name': 'Incline Dumbbell Curl', 'primary_muscle_group': 'Biceps', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Dumbbell', 'difficulty': 'INTERMEDIATE', 'description': 'Dumbbell curl on an incline bench for a longer stretch.'},
    {'name': 'Cable Curl', 'primary_muscle_group': 'Biceps', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Cable curl with straight or EZ-bar attachment.'},
    {'name': 'Preacher Curl', 'primary_muscle_group': 'Biceps', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Barbell', 'difficulty': 'BEGINNER', 'description': 'Preacher curl on a preacher bench.'},

    # ── TRICEPS ──
    {'name': 'Tricep Pushdown', 'primary_muscle_group': 'Triceps', 'secondary_muscles': '', 'type': 'ACCESSORY', 'equipment': 'Cable', 'difficulty': 'BEGINNER', 'description': 'Cable tricep pushdown with straight bar or rope.'},
    {'name': 'Close Grip Bench Press', 'primary_muscle_group': 'Triceps', 'secondary_muscles': 'Chest · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Bench press with hands closer together for tricep emphasis.'},
    {'name': 'Overhead Tricep Extension', 'primary_muscle_group': 'Triceps', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Dumbbell', 'difficulty': 'BEGINNER', 'description': 'Seated or standing overhead dumbbell tricep extension.'},
    {'name': 'Skull Crusher', 'primary_muscle_group': 'Triceps', 'secondary_muscles': '', 'type': 'ISOLATION', 'equipment': 'Barbell', 'difficulty': 'INTERMEDIATE', 'description': 'Lying EZ-bar or barbell skull crusher.'},
    {'name': 'Dip', 'primary_muscle_group': 'Triceps', 'secondary_muscles': 'Chest · Ant. Delt', 'type': 'COMPOUND', 'equipment': 'Bodyweight', 'difficulty': 'INTERMEDIATE', 'description': 'Tricep-focused dip — keep torso upright.'},

    # ── REAR DELT ──
    {'name': 'Reverse Pec Deck', 'primary_muscle_group': 'Rear Delt', 'secondary_muscles': 'Rhomboids', 'type': 'ISOLATION', 'equipment': 'Machine', 'difficulty': 'BEGINNER', 'description': 'Reverse pec deck machine for rear delt isolation.'},
    {'name': 'Band Pull-Apart', 'primary_muscle_group': 'Rear Delt', 'secondary_muscles': 'Rhomboids', 'type': 'ACCESSORY', 'equipment': 'Bodyweight', 'difficulty': 'BEGINNER', 'description': 'Resistance band pull-apart for rear delt and posture.'},

    # ── CORE ──
    {'name': 'Plank', 'primary_muscle_group': 'Core', 'secondary_muscles': '', 'type': 'ACCESSORY', 'equipment': 'Bodyweight', 'difficulty': 'BEGINNER', 'description': 'Hold a forearm plank with core braced.'},
    {'name': 'Hanging Leg Raise', 'primary_muscle_group': 'Core', 'secondary_muscles': 'Hip Flexors', 'type': 'ACCESSORY', 'equipment': 'Bodyweight', 'difficulty': 'INTERMEDIATE', 'description': 'Hanging leg raise — lift legs to parallel or above.'},
    {'name': 'Cable Woodchop', 'primary_muscle_group': 'Core', 'secondary_muscles': 'Obliques', 'type': 'ACCESSORY', 'equipment': 'Cable', 'difficulty': 'INTERMEDIATE', 'description': 'Cable woodchop for rotational core strength.'},
    {'name': 'Ab Rollout', 'primary_muscle_group': 'Core', 'secondary_muscles': '', 'type': 'ACCESSORY', 'equipment': 'Bodyweight', 'difficulty': 'INTERMEDIATE', 'description': 'Ab wheel rollout from knees or standing.'},
]


class Command(BaseCommand):
    help = 'Populate the Exercise library with ~50 exercises covering all major muscle groups.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Delete all existing exercises before populating.',
        )

    def handle(self, *args, **options):
        if options['clear']:
            deleted, _ = Exercise.objects.all().delete()
            self.stdout.write(self.style.WARNING(f'Deleted {deleted} existing exercises.'))

        created = 0
        skipped = 0

        for data in EXERCISES:
            obj, was_created = Exercise.objects.get_or_create(
                name=data['name'],
                defaults=data,
            )
            if was_created:
                created += 1
            else:
                skipped += 1

        self.stdout.write(self.style.SUCCESS(
            f'Done! Created {created} exercises, skipped {skipped} (already existed).'
        ))
        self.stdout.write(f'Total exercises in database: {Exercise.objects.count()}')
