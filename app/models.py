from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)

    brigadier_projects = relationship(
        "Project",
        back_populates="brigadier",
        foreign_keys="Project.brigadier_id",
    )
    worker_tasks = relationship(
        "Task",
        back_populates="worker",
        foreign_keys="Task.worker_id",
    )
    worker_reports = relationship(
        "Report",
        back_populates="worker",
        foreign_keys="Report.worker_id",
        passive_deletes=True,
    )


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    address = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False, default="active")
    brigadier_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    brigadier = relationship(
        "User",
        back_populates="brigadier_projects",
        foreign_keys=[brigadier_id],
    )

    tasks = relationship(
        "Task",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    reports = relationship(
        "Report",
        back_populates="project",
        passive_deletes=True,
    )


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="active")
    worker_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    project = relationship("Project", back_populates="tasks")
    worker = relationship("User", back_populates="worker_tasks", foreign_keys=[worker_id])
    photos = relationship(
        "Photo",
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    reports = relationship(
        "Report",
        back_populates="task",
        passive_deletes=True,
    )


class Photo(Base):
    __tablename__ = "photos"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(
        Integer,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    url = Column(String(500), nullable=False)
    type = Column(String(20), nullable=False)

    task = relationship("Task", back_populates="photos")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id = Column(
        Integer,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    worker_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    comment = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    project = relationship("Project", back_populates="reports")
    task = relationship("Task", back_populates="reports")
    worker = relationship("User", back_populates="worker_reports", foreign_keys=[worker_id])

    @property
    def task_status(self):
        return self.task.status if self.task else None


class FinanceProfile(Base):
    __tablename__ = "finance_profiles"

    id = Column(Integer, primary_key=True, index=True)
    telegram_user_id = Column(Integer, nullable=False, unique=True, index=True)
    mode = Column(String(16), nullable=False, default="smart")
    onboarding_step = Column(String(64), nullable=True)
    onboarding_completed = Column(Boolean, nullable=False, default=False)
    current_balance = Column(Integer, nullable=False, default=0)
    has_main_income = Column(Boolean, nullable=True)
    main_income_frequency = Column(String(255), nullable=True)
    main_income_amount = Column(Integer, nullable=True)
    has_extra_income = Column(Boolean, nullable=True)
    extra_income_amount = Column(Integer, nullable=True)
    mandatory_expenses_amount = Column(Integer, nullable=False, default=0)
    goal_saving_day = Column(Integer, nullable=True)
    last_monthly_summary_sent_for = Column(Date, nullable=True)
    pending_action = Column(String(64), nullable=True)
    pending_amount = Column(Integer, nullable=True)
    pending_label = Column(String(255), nullable=True)

    transactions = relationship(
        "FinanceTransaction",
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    category_aliases = relationship(
        "FinanceCategoryAlias",
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    mandatory_expenses = relationship(
        "FinanceMandatoryExpense",
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    goals = relationship(
        "FinanceGoal",
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def safe_to_spend(self):
        reserved_for_goals = sum(
            goal.planned_monthly_amount or 0
            for goal in self.goals
            if not goal.is_completed
        )
        return max(
            self.current_balance - self.mandatory_expenses_amount - reserved_for_goals,
            0,
        )


class FinanceTransaction(Base):
    __tablename__ = "finance_transactions"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(
        Integer,
        ForeignKey("finance_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    direction = Column(String(16), nullable=False)
    amount = Column(Integer, nullable=False)
    category = Column(String(100), nullable=False)
    note = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    profile = relationship("FinanceProfile", back_populates="transactions")


class FinanceCategoryAlias(Base):
    __tablename__ = "finance_category_aliases"
    __table_args__ = (
        UniqueConstraint(
            "profile_id",
            "alias",
            name="uq_finance_category_aliases_profile_alias",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(
        Integer,
        ForeignKey("finance_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    alias = Column(String(100), nullable=False)
    category = Column(String(100), nullable=False)

    profile = relationship("FinanceProfile", back_populates="category_aliases")


class FinanceMandatoryExpense(Base):
    __tablename__ = "finance_mandatory_expenses"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(
        Integer,
        ForeignKey("finance_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    monthly_amount = Column(Integer, nullable=False)
    billing_day = Column(Integer, nullable=False, default=1)
    last_reminder_sent_for = Column(Date, nullable=True)
    last_due_sent_for = Column(Date, nullable=True)
    last_auto_charged_for = Column(Date, nullable=True)

    profile = relationship("FinanceProfile", back_populates="mandatory_expenses")


class FinanceGoal(Base):
    __tablename__ = "finance_goals"

    id = Column(Integer, primary_key=True, index=True)
    profile_id = Column(
        Integer,
        ForeignKey("finance_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    target_amount = Column(Integer, nullable=False)
    current_amount = Column(Integer, nullable=False, default=0)
    target_date = Column(Date, nullable=True)
    planned_monthly_amount = Column(Integer, nullable=True)
    saving_day = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    profile = relationship("FinanceProfile", back_populates="goals")

    @property
    def remaining_amount(self):
        return max(self.target_amount - self.current_amount, 0)

    @property
    def progress_percent(self):
        if self.target_amount <= 0:
            return 0
        return min(int((self.current_amount / self.target_amount) * 100), 100)

    @property
    def is_completed(self):
        return self.current_amount >= self.target_amount
