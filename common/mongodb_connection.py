from pymongo import MongoClient
import pymongo

class MongoConnection:
    """
    Wrapper sederhana untuk koneksi dan operasi dasar MongoDB.
    Dirancang agar tiap operasi (insert/find/update/delete) aman dari error 
    dan mengembalikan response terstruktur.
    """

    def __init__(self, connection_string, db_name):
        self.connection_string = connection_string
        self.db_name = db_name
        self.client = None
        self.db = None
        self.__connect()

    # ======================================================
    # PRIVATE: Membuat koneksi MongoDB
    # ======================================================
    def __connect(self):
        try:
            self.client = MongoClient(self.connection_string)
            self.db = self.client[self.db_name]
            self.client.admin.command("ping")
            print(f"[MongoDB] ✅ Terhubung ke database: {self.db_name}")
        except Exception as error:
            print(f"[MongoDB] ❌ Gagal terhubung: {error}")

    # ======================================================
    # INSERT
    # ======================================================
    def insert(self, collection, data, multi=False):
        """
        Menambahkan satu atau beberapa dokumen ke collection.
        """
        result = {'status': False, 'data': None, 'message': 'Gagal menambahkan data.'}
        try:
            if multi:
                res = self.db[collection].insert_many(data)
                result['data'] = {'inserted_ids': [str(i) for i in res.inserted_ids]}
            else:
                res = self.db[collection].insert_one(data)
                result['data'] = {'inserted_id': str(res.inserted_id)}

            if res.acknowledged:
                result['status'] = True
                result['message'] = 'Berhasil menambahkan data.'
        except Exception as e:
            print(f"[MongoDB][insert] Error: {e}")
        return result

    # ======================================================
    # FIND
    # ======================================================
    def find(self, collection, query, project=None, limit=0, sort=None, multi=False):
        """
        Mencari data berdasarkan query. Bisa ambil satu atau banyak data.
        """
        result = {'status': False, 'data': None, 'message': 'Gagal mengambil data.'}
        try:
            project = project or {}
            sort = sort or []

            if multi:
                cursor = self.db[collection].find(query, projection=project)
                if sort:
                    cursor = cursor.sort(sort)
                if limit > 0:
                    cursor = cursor.limit(limit)
                data = list(cursor)
            else:
                data = self.db[collection].find_one(query, projection=project, sort=sort if sort else None)

            # Konversi ObjectId ke string
            if data:
                if isinstance(data, list):
                    for d in data:
                        if "_id" in d and not isinstance(d["_id"], str):
                            d["_id"] = str(d["_id"])
                else:
                    if "_id" in data and not isinstance(data["_id"], str):
                        data["_id"] = str(data["_id"])

                result.update({'status': True, 'data': data, 'message': 'Berhasil mengambil data.'})
        except Exception as e:
            print(f"[MongoDB][find] Error: {e}")
        return result

    # ======================================================
    # UPDATE
    # ======================================================
    def update(self, collection, query, data, multi=False):
        """
        Memperbarui data di collection.
        """
        result = {'status': False, 'message': 'Gagal memperbarui data.'}
        try:
            op = self.db[collection].update_many if multi else self.db[collection].update_one
            res = op(query, data)

            if res.modified_count > 0:
                result.update({'status': True, 'message': f'Berhasil memperbarui {res.modified_count} data.'})
            elif res.matched_count > 0:
                result.update({'status': True, 'message': 'Tidak ada perubahan, data sudah sesuai.'})
        except Exception as e:
            print(f"[MongoDB][update] Error: {e}")
        return result

    # ======================================================
    # DELETE
    # ======================================================
    def delete(self, collection, query, multi=False):
        """
        Menghapus data dari collection berdasarkan query.
        """
        result = {'status': False, 'message': 'Gagal menghapus data atau data tidak ditemukan.'}
        try:
            op = self.db[collection].delete_many if multi else self.db[collection].delete_one
            res = op(query)
            if res.deleted_count > 0:
                result.update({'status': True, 'message': f'Berhasil menghapus {res.deleted_count} data.'})
        except Exception as e:
            print(f"[MongoDB][delete] Error: {e}")
        return result
