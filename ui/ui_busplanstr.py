import time
import streamlit as st
import pandas as pd

from datetime import date
from models import SessionLocal, BusinessPlanStr, TaskImportanceEnum, DB_PATH
from utils.helpers import Helpers

from services.service_busplanstr import ServiceBusplanStr
from services.service_busplan import ServiceBusplan
from services.service_project import ServiceProject
from services.service_task import ServiceTask
from models import BusinessPlanStr, TaskImportanceEnum
from ui.ui_tasks import UiTasks


class UiBusplanStr:
    """Интерфейс строк бизнес-плана, сроков, оплат и связанных задач."""

    # =========================================================
    # 1. ТАБЛИЦА СТРОК БИЗНЕС-ПЛАНА
    # =========================================================
    @staticmethod
    def render_table(busplan_id):
    
        rows = ServiceBusplanStr.get_busplanstr_by_busplan(busplan_id)
    
        if not rows:
            st.info("Строки бизнес-плана пока не добавлены.")
            return
    
        df = pd.DataFrame(rows)
    
        # Сохраняем полный DataFrame для определения выбранной строки
        df_display = df.drop(columns=["bpstr_id", "company_id", "job_id"])
    
        event = st.dataframe(
            df_display,
            hide_index=True,
            on_select="rerun",
            selection_mode="single-row",
            width="stretch"
        )
    
        selected_rows = event.selection.rows
    
        if selected_rows:
            selected_index = selected_rows[0]
    
            # Получаем ID строки БП, даже если выбрана вторая или третья оплата
            bpstr_id = df.iloc[selected_index]["bpstr_id"]
            job_id = df.iloc[selected_index]["job_id"]
    
            st.session_state["bpstr_selected_id"] = bpstr_id
            st.session_state["job_selected_id"] = job_id
    
        bpstr_id = st.session_state.get("bpstr_selected_id")
        job_id = st.session_state.get("job_selected_id")
        
        if bpstr_id:
            col1, col2 = st.columns([2, 1])

            with col1:
                st.button(
                    "Добавить сроки, оплату и задачу",
                    type="primary",
                    width="stretch",
                    key="add_job_task",
                    on_click=lambda: st.session_state.update({
                        "show_add_job_task": True
                    })
                )

            with col2:
                if st.button(
                    "Удалить строку",
                    width="stretch",
                    key=f"delete_bpstr_{bpstr_id}"
                ):
                    res, msg = ServiceBusplanStr.db_busplanstr_delete(
                        bpstr_id
                    )

                    if res:
                        st.session_state.pop("bpstr_selected_id", None)
                        st.session_state.pop("job_selected_id", None)
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
    
        if st.session_state.get("show_add_job_task") and bpstr_id:
            UiBusplanStr.render_dialog_add_job_task(bpstr_id)

        st.divider()
        st.subheader("Задачи по выбранной строке")

        if job_id is None:
            st.info("Выбери строку с оплатой, чтобы увидеть связанные задачи.")
        
        else:
            switch_actual = st.checkbox(
                "Только актуальные задачи",
                value=True,
                key=f"job_tasks_actual_{job_id}"
            )
        
            tasks = ServiceTask.get_tasks_by_job(job_id)
            if tasks:
                for task in tasks:
                    UiTasks.render_task(
                        task=task,
                        switch_actual=switch_actual,
                        filt=None
                    )
            else:
                st.info("К выбранной оплате задачи ещё не привязаны.")



    # =========================================================
    # 2. ДОБАВЛЕНИЕ СТРОКИ БИЗНЕС-ПЛАНА
    # =========================================================

    @staticmethod
    @st.dialog(
        title="Добавление строк бизнес-плана",
        width="large",
        dismissible=False,
        on_dismiss="ignore"
    )
    def render_dialog_add():

        busplan = st.session_state.get("busplan_selected")

        if not busplan:
            st.warning("Сначала выберите бизнес-план.")
            return

        st.subheader(f"Бизнес-план: {busplan.name}")

        mode = st.radio(
            "Способ добавления",
            [
                "Создать новую строку",
                "Скопировать строки из другого бизнес-плана"
            ],
            key="bpstr_add_mode",
            horizontal=False
        )

        # =====================================================
        # 1. СОЗДАНИЕ НОВОЙ СТРОКИ
        # =====================================================

        if mode == "Создать новую строку":

            options = ServiceBusplanStr.get_form_options(
                busplan.project
            )

            if options is None:
                st.error("Не удалось загрузить данные.")
                return

            company_index = next(
                (
                    i for i, company in enumerate(options["companies"])
                    if company[1] == "ГПН-ГЕО"
                ),
                0
            )

            stage_index = next(
                (
                    i for i, stage in enumerate(options["stages"])
                    if stage[1] == "Поиск"
                ),
                0
            )

            company_id = UiBusplanStr.select_option(
                "Компания",
                options["companies"],
                "bpstr_company",
                index=company_index
            )

            facility_id = UiBusplanStr.select_option(
                "Объект бизнес-плана",
                options["facilities"],
                "bpstr_facility"
            )

            costitem_id = UiBusplanStr.select_option(
                "Статья затрат",
                options["costitems"],
                "bpstr_costitem"
            )

            stage_id = UiBusplanStr.select_option(
                "Этап проекта",
                options["stages"],
                "bpstr_stage",
                index=stage_index
            )

            st.divider()

            col1, col2 = st.columns(2)

            with col1:
                save = st.button(
                    "Создать строку",
                    type="primary",
                    width="stretch",
                    key="bpstr_create_save"
                )

            with col2:
                cancel = st.button(
                    "Отмена",
                    width="stretch",
                    key="bpstr_create_cancel"
                )

            if cancel:
                Helpers.form_close("busplanstr_show_form_add")

            if save:

                if company_id is None:
                    st.error("Необходимо выбрать компанию.")
                    return

                try:
                    res, msg = ServiceBusplanStr.db_busplanstr_insert(
                        businessplan_id=busplan.id,
                        company_id=company_id,
                        facility_id=facility_id,
                        costitem_id=costitem_id,
                        stage_id=stage_id
                    )

                    if res:
                        st.success(msg)
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(msg)

                except Exception as e:
                    st.error(
                        f"Ошибка при создании строки бизнес-плана: {e}"
                    )

        # =====================================================
        # 2. КОПИРОВАНИЕ СТРОК ИЗ ДРУГОГО БИЗНЕС-ПЛАНА
        # =====================================================

        else:

            busplans = ServiceBusplanStr.get_busplans_for_copy(
                project_id=busplan.project,
                current_bp_id=busplan.id
            )

            if not busplans:
                st.info(
                    "В этом проекте нет других бизнес-планов."
                )
                return

            selected_bp = st.selectbox(
                "Бизнес-план-источник",
                options=busplans,
                format_func=lambda x: f"{x[1]} ({x[2]})",
                key="bpstr_source_busplan"
            )

            if selected_bp is None:
                return

            source_bp_id = selected_bp[0]

            source_rows = ServiceBusplanStr.get_bpstr_for_copy(
                source_bp_id
            )

            if not source_rows:
                st.info(
                    "В выбранном бизнес-плане нет строк."
                )
                return

            st.divider()
            st.subheader("Выбор строк для копирования")

                        
            # -------------------------------------------------
            # Выбор всех строк
            # -------------------------------------------------

            select_all_key = "bpstr_copy_all"
            select_key = "bpstr_copy_selected"
            source_key = "bpstr_copy_source_id"

            # Если изменился бизнес-план-источник,
            # сбрасываем предыдущий выбор.
            if st.session_state.get(source_key) != source_bp_id:

                st.session_state[source_key] = source_bp_id
                st.session_state[select_all_key] = False
                st.session_state[select_key] = []


            # Callback срабатывает только при изменении галочки
            def update_copy_selection():

                if st.session_state[select_all_key]:
                    st.session_state[select_key] = source_rows
                else:
                    st.session_state[select_key] = []


            select_all = st.checkbox(
                "Выбрать все строки",
                key=select_all_key,
                on_change=update_copy_selection
            )


            # -------------------------------------------------
            # Список строк
            # -------------------------------------------------

            selected_rows = st.multiselect(
                "Отметьте необходимые строки",
                options=source_rows,
                format_func=lambda x: x[1],
                key=select_key
            )


            selected_ids = [
                row[0] for row in selected_rows
            ]

            st.caption(
                f"Выбрано строк: {len(selected_ids)} из {len(source_rows)}"
            )

            st.divider()

            # -------------------------------------------------
            # Сохранение
            # -------------------------------------------------

            col1, col2 = st.columns(2)

            with col1:
                save = st.button(
                    "Скопировать выбранные строки",
                    type="primary",
                    width="stretch",
                    key="bpstr_copy_save",
                    disabled=not selected_ids
                )

            with col2:
                cancel = st.button(
                    "Отмена",
                    width="stretch",
                    key="bpstr_copy_cancel"
                )

            if cancel:
                Helpers.form_close("busplanstr_show_form_add")

            if save:

                try:
                    res, msg = ServiceBusplanStr.db_busplanstr_copy(
                        target_bp_id=busplan.id,
                        source_row_ids=selected_ids
                    )

                    if res:
                        st.success(msg)
                        time.sleep(1)

                        st.session_state.pop(select_key, None)
                        st.session_state.pop(select_all_key, None)
                        st.session_state.pop(source_key, None)

                        st.rerun()

                    else:
                        st.error(msg)

                except Exception as e:
                    st.error(
                        f"Ошибка копирования строк бизнес-плана: {e}"
                    )

    # =========================================================
    # 3. ДОБАВЛЕНИЕ JOB И TASK К ВЫБРАННОЙ СТРОКЕ БП
    # =========================================================

    
    @staticmethod
    @st.dialog(
        title="Добавление сроков, оплаты и задачи",
        width="large",
        dismissible=False,
        on_dismiss="ignore"
    )
    def render_dialog_add_job_task(bpstr_id):

        busplan_selected = st.session_state.get("busplan_selected")

        if not busplan_selected:
            st.warning("Не выбран бизнес-план.")
            return

        st.subheader(f"Строка бизнес-плана № {bpstr_id}")

        options = ServiceBusplanStr.get_form_options(
            busplan_selected.project
        )

        if options is None:
            st.error("Не удалось загрузить данные для заполнения формы.")
            return

        # -----------------------------------------------------
        # 1. ВЫБОР РЕЖИМА
        # -----------------------------------------------------

        mode = st.radio(
            "Способ добавления задачи",
            [
                "Создать новую задачу",
                "Выбрать существующую задачу"
            ],
            horizontal=True,
            key=f"job_task_mode_{bpstr_id}"
        )

        # -----------------------------------------------------
        # 2. СРОКИ И ОПЛАТА (JOB)
        # -----------------------------------------------------

        st.divider()
        st.subheader("Сроки и оплата")

        col1, col2 = st.columns(2)

        with col1:

            dt_start = st.date_input(
                "⏳ Начало",
                value=date.today(),
                key=f"job_dt_start_{bpstr_id}"
            )

            plan_dev_dt = st.date_input(
                "📅 Дата освоения",
                value=date.today(),
                key=f"job_plan_dev_dt_{bpstr_id}"
            )

            plan_dev_cost = st.number_input(
                "Освоение, руб.",
                min_value=0.0,
                value=0.0,
                key=f"job_plan_dev_cost_{bpstr_id}"
            )

        with col2:

            dt_end = st.date_input(
                "🔥 Завершение",
                value=date.today(),
                key=f"job_dt_end_{bpstr_id}"
            )

            plan_fin_dt = st.date_input(
                "📅 Дата финансирования",
                value=date.today(),
                key=f"job_plan_fin_dt_{bpstr_id}"
            )

            plan_fin_cost = st.number_input(
                "Финансирование, руб.",
                min_value=0.0,
                value=0.0,
                key=f"job_plan_fin_cost_{bpstr_id}"
            )

        st.divider()

        # -----------------------------------------------------
        # 3. ДАННЫЕ ЗАДАЧИ
        # -----------------------------------------------------

        task_id = None

        if mode == "Создать новую задачу":

            st.subheader("Новая задача")

            task_name = st.text_input(
                "Наименование задачи",
                key=f"job_task_name_{bpstr_id}"
            )

            task_desc = st.text_area(
                "Описание задачи",
                key=f"job_task_desc_{bpstr_id}"
            )

            employee_responsible = UiBusplanStr.select_option(
                "Ответственный",
                options["employees"],
                f"job_employee_{bpstr_id}"
            )

            importance_names = {
                TaskImportanceEnum.LOW: "Низкая",
                TaskImportanceEnum.MIDDLE: "Средняя",
                TaskImportanceEnum.HIGH: "Высокая"
            }

            importance = st.selectbox(
                "Важность задачи",
                options=list(importance_names.keys()),
                format_func=lambda x: importance_names[x],
                key=f"job_task_importance_{bpstr_id}",
                index=2
            )

            doc = st.text_input(
                "📂 Документы",
                help="Место размещения документов",
                key=f"job_task_doc_{bpstr_id}"
            )

            # -------------------------------------------------
            # ОБЛАСТИ ЗАДАЧИ
            # -------------------------------------------------

            busplan = ServiceBusplan.get_busplan__id(
                busplan_selected.id
            )

            project = ServiceProject.get_project_by_busplan_id(
                busplan.id
            )

            company_ids = ServiceProject.get_project_license_companies(
                project.id
            )

            license_ids = ServiceProject.get_project_licenses(
                project.id
            )

            bpstr_rows = ServiceBusplanStr.get_busplanstr_by_busplan(
                busplan.id
            )

            selected_row = next(
                (
                    row for row in bpstr_rows
                    if row["bpstr_id"] == bpstr_id
                ),
                None
            )

            if selected_row:
                selected_company_id = selected_row.get("company_id")

                if (
                    selected_company_id
                    and selected_company_id not in company_ids
                ):
                    company_ids.append(selected_company_id)

            relation = {
                "companies": company_ids,
                "divisions": [project.division],
                "projects": [busplan.project],
                "licenses": license_ids,
                "facilities": []
            }

            with st.expander(
                label="🔖 Области задачи",
                icon=":material/hub:"
            ):

                companies, licenses, divisions, facilities, projects = (
                    UiTasks.render_task_hub_h(relation)
                )

        else:

            st.subheader("Существующая задача")

            existing_tasks = (
                ServiceBusplanStr.get_existing_tasks_for_bpstr(
                    int(bpstr_id)
                )
            )

            if not existing_tasks:
                st.info(
                    "Для этого проекта, объекта и статьи затрат "
                    "пока нет подходящих задач. "
                    "Выбери создание новой задачи."
                )
                task_id = None

            else:

                selected_task = st.selectbox(
                    "Выбери задачу",
                    options=existing_tasks,
                    format_func=lambda x: x[1],
                    key=f"existing_task_{bpstr_id}"
                )

                task_id = selected_task[0]

                st.caption(
                    "К выбранной задаче будут добавлены новые сроки "
                    "и оплата. Существующие записи не изменятся."
                )

        st.divider()

        # -----------------------------------------------------
        # 4. КНОПКИ
        # -----------------------------------------------------

        col1_btn, col2_btn = st.columns(2)

        with col1_btn:

            save = st.button(
                "Сохранить",
                type="primary",
                width="stretch",
                key=f"save_job_task_{bpstr_id}",
                disabled=(
                    mode == "Выбрать существующую задачу"
                    and task_id is None
                )
            )

        with col2_btn:

            cancel = st.button(
                "Отмена",
                width="stretch",
                key=f"cancel_job_task_{bpstr_id}"
            )

        if cancel:
            st.session_state["show_add_job_task"] = False
            st.rerun()

        # -----------------------------------------------------
        # 5. СОХРАНЕНИЕ
        # -----------------------------------------------------

        if save:

            employee_created = st.session_state.employee.id

            try:

                if mode == "Создать новую задачу":

                    if not task_name.strip():
                        st.error(
                            "Поле «Наименование задачи» обязательно."
                        )
                        return

                    res, msg = ServiceBusplanStr.db_job_task_insert(
                        bpstr_id=int(bpstr_id),

                        # Данные Job
                        dt_start=dt_start,
                        dt_end=dt_end,
                        plan_fin_dt=plan_fin_dt,
                        plan_fin_cost=plan_fin_cost,
                        plan_dev_dt=plan_dev_dt,
                        plan_dev_cost=plan_dev_cost,

                        # Данные Task
                        task_name=task_name.strip(),
                        task_desc=task_desc or None,
                        employee_created=employee_created,
                        employee_responsible=employee_responsible,
                        importance=importance,
                        doc=doc or None,

                        # Области задачи
                        companies=companies,
                        licenses=licenses,
                        divisions=divisions,
                        facilities=facilities,
                        projects=projects
                    )

                else:

                    res, msg = ServiceBusplanStr.db_job_existing_task_insert(
                        bpstr_id=int(bpstr_id),
                        task_id=int(task_id),

                        # Данные Job
                        dt_start=dt_start,
                        dt_end=dt_end,
                        plan_fin_dt=plan_fin_dt,
                        plan_fin_cost=plan_fin_cost,
                        plan_dev_dt=plan_dev_dt,
                        plan_dev_cost=plan_dev_cost
                    )

                if res:
                    st.success(msg)
                    time.sleep(1)

                    st.session_state["show_add_job_task"] = False

                    # Сбрасываем выбранную оплату,
                    # чтобы после сохранения обновился список.
                    st.session_state.pop("job_selected_id", None)

                    st.rerun()

                else:
                    st.error(msg)

            except Exception as e:
                st.error(
                    f"Ошибка при добавлении сроков, оплаты и задачи: {e}"
                )


    # =========================================================
    # 4. ВЫПАДАЮЩИЙ СПИСОК
    # =========================================================

    @staticmethod
    def select_option(label, options, key, index=0):
        """
        Выпадающий список с возможностью не выбирать значение.

        options: список кортежей (id, name).
        Возвращает ID выбранного элемента.
        """

        if not options:
            st.warning(f"Нет доступных значений для поля «{label}».")
            return None

        selected = st.selectbox(
            label,
            options=options,
            format_func=lambda x: x[1],
            key=key,
            index=index
        )

        return selected[0]
