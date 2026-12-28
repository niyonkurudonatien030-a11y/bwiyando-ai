from tkinter import *
from tkinter import messagebox

root = Tk()
root.title("Milk calculator")
root.geometry("300x230")

litres = StringVar(value="10")
price = StringVar(value="400")
result = StringVar()


def calculate():
    try:
        total = float(litres.get()) * float(price.get())
    except ValueError:
        messagebox.showerror("Numbers only", "Write numbers in both boxes.")
        return
    result.set(f"Total: {total:,.0f} RWF")
    print(litres.get(), "L x", price.get(), "RWF =", total)


Label(root, text="Milk calculator", font=("Arial", 16, "bold")).pack(pady=8)

form = Frame(root)
form.pack()
Label(form, text="Litres").grid(row=0, column=0, sticky="e", padx=6, pady=4)
Entry(form, textvariable=litres).grid(row=0, column=1)
Label(form, text="Price per litre").grid(row=1, column=0, sticky="e", padx=6, pady=4)
Entry(form, textvariable=price).grid(row=1, column=1)

Button(root, text="Calculate", bg="#1e8449", fg="white", width=14, command=calculate).pack(pady=10)
Label(root, textvariable=result, font=("Arial", 12, "bold"), fg="#12407a").pack()

root.mainloop()
