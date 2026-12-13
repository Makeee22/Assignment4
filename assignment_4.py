import csv
import os
import psycopg
import pymongo
from psycopg.rows import dict_row

postgres_db = psycopg.connect(host="localhost", port="5432", dbname="assignment_4", user="postgres", password="admin", row_factory=dict_row)
pg_cursor = postgres_db.cursor()

mg_connection = pymongo.MongoClient("mongodb://localhost:27017")
database = mg_connection["assignment_4"]
collection = database["transactions"]

def menu():
    print("\nSelect an option: \n\n"
    "1) get PostgreSQL data\n"
    "2) get MongoDB data\n"
    "3) get data from both databases\n\n"
    "4) print data\n"
    "5) modify data\n"
    "6) exit\n")

def loaddata():

    file = open(os.path.join(os.path.dirname(__file__), "Sales_transactions_2022_2025.csv"), encoding="utf-8")
    rows = list(csv.DictReader(file))
    file.close()

    pg_cursor.execute("DROP TABLE IF EXISTS transactions")
    pg_cursor.execute("CREATE TABLE transactions (" + " TEXT, ".join(rows[0].keys()) + " TEXT)")
    collection.drop()

    added = set()
    for row in rows:
        row = {key.lower(): row[key] for key in row}

        if row["transaction_id"] in added:
            continue
        added.add(row["transaction_id"])

        # 1st row -> PostgreSQL, 2nd row -> MongoDB, 3rd row -> both, and so on
        place = len(added) % 3
        if place == 1 or place == 0:
            pg_cursor.execute("INSERT INTO transactions VALUES (" + ", ".join(["%s"] * len(row)) + ")", list(row.values()))
        if place == 2 or place == 0:
            collection.insert_one(row)

    postgres_db.commit()
    print(str(len(added)) + " transactions loaded.")

def getdata(value):

    city = input("Search by city (Enter = all): ").strip()
    data = []

    if value == 1 or value == 3:
        pg_cursor.execute("SELECT * FROM transactions WHERE city ILIKE %s", ("%" + city + "%",))
        data = pg_cursor.fetchall()
        postgres_db.commit()
        print("PostgreSQL data retrieved.")
    if value == 2 or value == 3:
        ids = set(row["transaction_id"] for row in data)
        for row in collection.find({"city": {"$regex": city, "$options": "i"}}):
            if row["transaction_id"] not in ids:
                data.append(row)
        print("MongoDB data retrieved.")

    return data

def printdata(data):

    print("\ncolumns: transaction_id / customer / product / city / quantity / order_status\n")
    for p in data:
        print(p['transaction_id'] + " / " + p['customer_name'] + " / " + p['product_name'] + " / " + p['city'] + " / " + p['quantity'] + " / " + p['order_status'])
    print(str(len(data)) + " transactions.")
    return 0

def replicate(transaction_id, new_value):

    collection.update_one(
        {"transaction_id": transaction_id},
        {"$set": {"order_status": new_value}}
    )

    copy = collection.find_one({"transaction_id": transaction_id})
    if copy["order_status"] == new_value:
        print("Change replicated to MongoDB.")
    else:
        print("Replication failed!")

def setdata():

    print("Please insert the transaction ID to be modified. 0 to exit.")
    transaction_id = input("Transaction ID: ").strip().upper()

    if transaction_id == "0":
        print("Back to menu...")
        return 0

    pg_cursor.execute("SELECT * FROM transactions WHERE transaction_id = %s", (transaction_id,))
    pg_row = pg_cursor.fetchone()
    postgres_db.commit()
    mongo_row = collection.find_one({"transaction_id": transaction_id})

    if pg_row is None and mongo_row is None:
        print("Transaction not found.")
        return 0

    if pg_row is not None:
        print("current order status: " + pg_row['order_status'])
    else:
        print("current order status: " + mongo_row['order_status'])
    new_value = input("Insert new order status: ").strip()

    if pg_row is not None:
        pg_cursor.execute("UPDATE transactions SET order_status = %s WHERE transaction_id = %s", (new_value, transaction_id))
        postgres_db.commit()
        print("New value changed in PostgreSQL!")
        if mongo_row is not None:
            replicate(transaction_id, new_value)
    else:
        collection.update_one(
            {"transaction_id": transaction_id},
            {"$set": {"order_status": new_value}}
        )
        print("New value changed in MongoDB!")

    return 0

def main():

    #loaddata()   # run once to load the CSV into the databases
    data = []
    exitFlag = 0
    while(exitFlag == 0):
        menu()
        selection = int(input("Insert selection:"))

        if selection in range (1, 4):
            data = getdata(selection)
        elif selection == 4:
            printdata(data)
        elif selection == 5:
            setdata()
        elif selection == 6:
            print("Shutting program down...")
            exitFlag = 1
        else:
            print("Invalid input, please insert a number")


    return 0

main()
