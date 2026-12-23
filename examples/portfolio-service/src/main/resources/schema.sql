create table stock (
    run_id uuid primary key,
    units integer not null check (units >= 0)
);
create table ledger (
    run_id uuid references stock(run_id) on delete cascade,
    delivery char(1) not null,
    status integer not null default 0 check (status in (0, 1, 2)),
    primary key (run_id, delivery)
);
