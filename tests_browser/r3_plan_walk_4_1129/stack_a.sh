#!/bin/bash
# Lane W4: build databases ofo_tpl (migrated template) and ofo_tg (stack A) on the frozen build; usage: stack_a.sh
W=/home/user/OptionsForOptions2/tests_browser/r3_plan_walk_4_1129; source $W/env.sh
for d in ofo_tpl ofo_tg; do
  psql -q -d postgres -c "DROP DATABASE IF EXISTS $d WITH (FORCE)" -c "CREATE DATABASE $d" -c "REVOKE CONNECT ON DATABASE $d FROM PUBLIC" -c "GRANT CONNECT ON DATABASE $d TO ofo_app"
  (cd $BUILD && ALEMBIC_DATABASE_URL=postgresql+asyncpg://postgres:$PGPASSWORD@127.0.0.1:5432/$d python -m alembic -c backend/ofo_app/alembic.ini upgrade head 2>&1 | tail -1)
done
