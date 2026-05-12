import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime, timedelta
from backend import (
    create_user, get_all_users,
    create_table, get_all_tables,
    create_booking, get_all_bookings, check_table_availability, is_table_number_exists
)


class BookingApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Админ-панель: Система бронирования")
        self.geometry("1400x800")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        self.create_users_tab()
        self.create_tables_tab()
        self.create_bookings_tab()
        self.create_new_booking_tab()
        self.min_number_tables = 1
        self.max_number_tables = 12

    def create_users_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="👤 Пользователи")

        self.tree_users = ttk.Treeview(frame, show="headings")
        self.tree_users.pack(fill="both", expand=True, pady=5)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)
        ttk.Button(btn_frame, text="Обновить", command=self.refresh_users).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Добавить пользователя", command=self.add_user_window).pack(side="left", padx=5)

        self.refresh_users()

    def refresh_users(self):
        for item in self.tree_users.get_children():
            self.tree_users.delete(item)
        users = get_all_users()
        if users:
            columns = list(users[0].keys())
            self.tree_users["columns"] = columns
            for col in columns:
                self.tree_users.heading(col, text=col.capitalize())
                self.tree_users.column(col, width=140)
            for u in users:
                self.tree_users.insert("", "end", values=[u.get(col) for col in columns])

    def add_user_window(self):
        win = tk.Toplevel(self)
        win.title("Новый пользователь")
        win.geometry("420x280")

        ttk.Label(win, text="Telegram ID:").pack(pady=5)
        tg_id_e = ttk.Entry(win, width=50)
        tg_id_e.pack()

        ttk.Label(win, text="ФИО:").pack(pady=5)
        name_e = ttk.Entry(win, width=50)
        name_e.pack()

        # Передаем tg_id_e вместо email_e
        ttk.Button(win, text="Создать", command=lambda: self.save_new_user(win, tg_id_e, name_e)).pack(pady=20)

    def save_new_user(self, win, tg_id_e, name_e):
        tg_id = tg_id_e.get().strip()
        name = name_e.get().strip()

        if not tg_id:
            messagebox.showerror("Ошибка", "Telegram ID обязателен!")
            return

        try:
            # Вызываем функцию с правильным аргументом telegram_id
            create_user(telegram_id=tg_id, full_name=name)
            win.destroy()
            self.refresh_users()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось создать пользователя: {e}")

    def create_tables_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="🪑 Столики")

        self.tree_tables = ttk.Treeview(frame, show="headings")
        self.tree_tables.pack(fill="both", expand=True, pady=5)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)
        ttk.Button(btn_frame, text="Обновить", command=self.refresh_tables).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Добавить столик", command=self.add_table_window).pack(side="left", padx=5)

        self.refresh_tables()

    def refresh_tables(self):
        for item in self.tree_tables.get_children():
            self.tree_tables.delete(item)
        tables = get_all_tables()
        if tables:
            columns = list(tables[0].keys())
            self.tree_tables["columns"] = columns
            for col in columns:
                self.tree_tables.heading(col, text=col.capitalize())
                self.tree_tables.column(col, width=130)
            for t in tables:
                self.tree_tables.insert("", "end", values=[t.get(col) for col in columns])

    def add_table_window(self):
        win = tk.Toplevel(self)
        win.title("Новый столик")
        win.geometry("420x320")

        ttk.Label(win, text="Номер столика:").pack(pady=5)
        num_e = ttk.Entry(win, width=50)
        num_e.pack()

        ttk.Label(win, text="Название:").pack(pady=5)
        name_e = ttk.Entry(win, width=50)
        name_e.pack()

        ttk.Label(win, text="Количество мест:").pack(pady=5)
        cap_e = ttk.Entry(win, width=50)
        cap_e.insert(0, "4")
        cap_e.pack()

        ttk.Button(win, text="Создать", command=lambda: self.save_new_table(win, num_e, name_e, cap_e)).pack(pady=20)

    def save_new_table(self, win, num_e, name_e, cap_e):
        try:
            num_text = num_e.get().strip()
            cap_text = cap_e.get().strip()
            name = name_e.get().strip() or None

            if not num_text or not cap_text:
                messagebox.showerror("Ошибка", "Поля 'Номер' и 'Места' обязательны!")
                return

            number = int(num_text)
            capacity = int(cap_text)


            if not (self.min_number_tables <= capacity <= self.max_number_tables):
                messagebox.showerror("Ошибка", f"Количество мест должно быть в диапазоне от {self.min_number_tables} до {self.max_number_tables}!")
                return

            if is_table_number_exists(number):
                messagebox.showerror("Ошибка", f"Столик №{number} уже существует в базе!")
                return

            create_table(number, name, capacity)
            win.destroy()
            self.refresh_tables()
            messagebox.showinfo("Успех", f"Столик №{number} успешно добавлен.")

        except ValueError:
            messagebox.showerror("Ошибка", "Номер и количество мест должны быть целыми числами!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить столик: {e}")

    def create_bookings_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="📅 Все бронирования")

        self.tree_bookings = ttk.Treeview(frame, show="headings")
        self.tree_bookings.pack(fill="both", expand=True, pady=5)

        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill="x", pady=5)
        ttk.Button(btn_frame, text="🔄 Обновить список", command=self.refresh_bookings).pack(side="left", padx=5)

        self.refresh_bookings()

    def refresh_bookings(self):
        for item in self.tree_bookings.get_children():
            self.tree_bookings.delete(item)

        bookings = get_all_bookings()
        if bookings:
            columns = list(bookings[0].keys())
            self.tree_bookings["columns"] = columns
            for col in columns:
                self.tree_bookings.heading(col, text=col.replace("_", " ").capitalize())
                self.tree_bookings.column(col, width=120, anchor="center")

            for b in bookings:
                values = []
                for col in columns:
                    val = b.get(col)
                    if isinstance(val, datetime):
                        values.append(val.strftime("%d.%m %H:%M"))
                    else:
                        values.append(val)
                self.tree_bookings.insert("", "end", values=values)

    def create_new_booking_tab(self):
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text="➕ Создать бронь вручную")

        input_frame = ttk.LabelFrame(frame, text=" Параметры бронирования ")
        input_frame.pack(padx=20, pady=20, fill="x")

        ttk.Label(input_frame, text="ID пользователя:").grid(row=0, column=0, sticky="w", padx=10, pady=8)
        self.user_id_entry = ttk.Entry(input_frame, width=30)
        self.user_id_entry.grid(row=0, column=1, padx=10, pady=8)

        ttk.Label(input_frame, text="ID столика:").grid(row=1, column=0, sticky="w", padx=10, pady=8)
        self.table_id_entry = ttk.Entry(input_frame, width=30)
        self.table_id_entry.grid(row=1, column=1, padx=10, pady=8)

        ttk.Label(input_frame, text="Дата (ГГГГ-ММ-ДД):").grid(row=2, column=0, sticky="w", padx=10, pady=8)
        self.date_entry = ttk.Entry(input_frame, width=30)
        self.date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.date_entry.grid(row=2, column=1, padx=10, pady=8)

        ttk.Label(input_frame, text="Время начала (ЧЧ:ММ):").grid(row=3, column=0, sticky="w", padx=10, pady=8)
        self.start_time_entry = ttk.Entry(input_frame, width=30)
        self.start_time_entry.insert(0, "18:00")
        self.start_time_entry.grid(row=3, column=1, padx=10, pady=8)

        ttk.Label(input_frame, text="Время окончания (ЧЧ:ММ):").grid(row=4, column=0, sticky="w", padx=10, pady=8)
        self.end_time_entry = ttk.Entry(input_frame, width=30)
        self.end_time_entry.insert(0, "21:00")
        self.end_time_entry.grid(row=4, column=1, padx=10, pady=8)

        # Кнопка
        ttk.Button(frame, text="✅ Проверить и забронировать",
                   command=self.make_booking).pack(pady=20)

    def make_booking(self):
        try:
            user_id = int(self.user_id_entry.get().strip())
            table_id = int(self.table_id_entry.get().strip())
            date_str = self.date_entry.get().strip()
            start_str = self.start_time_entry.get().strip()
            end_str = self.end_time_entry.get().strip()

            starts_at = datetime.strptime(f"{date_str} {start_str}", "%Y-%m-%d %H:%M")
            ends_at = datetime.strptime(f"{date_str} {end_str}", "%Y-%m-%d %H:%M")

            if ends_at <= starts_at:
                messagebox.showerror("Ошибка", "Время окончания должно быть позже времени начала!")
                return

            if starts_at < datetime.now():
                if not messagebox.askyesno("Внимание", "Вы бронируете на прошедшее время. Продолжить?"):
                    return

            if not check_table_availability(table_id, starts_at, ends_at):
                messagebox.showerror("Занято", f"Столик №{table_id} в этот период уже занят!")
                return

            result = create_booking(
                user_id=user_id,
                table_id=table_id,
                starts_at=starts_at,
                ends_at=ends_at
            )

            if result:
                messagebox.showinfo("Успех", f"Бронирование #{result['id']} успешно создано!")
                self.refresh_bookings()
                self.user_id_entry.delete(0, tk.END)
                self.table_id_entry.delete(0, tk.END)

        except ValueError as ve:
            messagebox.showerror("Ошибка формата",
                                 "Убедитесь, что ID — числа, а дата и время в формате ГГГГ-ММ-ДД и ЧЧ:ММ")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Произошла непредвиденная ошибка: {e}")


if __name__ == "__main__":
    app = BookingApp()
    app.mainloop()