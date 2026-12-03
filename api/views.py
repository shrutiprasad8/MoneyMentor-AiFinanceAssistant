from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from expenses.ml import predict_expense_category, update_expense_dataset


class PredictCategory(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user_input = request.data.get('description', '')
        predicted_category = predict_expense_category(user_input)
        return Response({'predicted_category': predicted_category}, status=status.HTTP_200_OK)


class UpdateDataset(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        new_data = request.data.get('new_data') or {}
        if 'description' in new_data and 'category' in new_data:
            update_expense_dataset(new_data['description'], new_data['category'])
            return Response({'status': 'updated'}, status=status.HTTP_200_OK)
        return Response({'error': 'description and category are required'}, status=status.HTTP_400_BAD_REQUEST)
